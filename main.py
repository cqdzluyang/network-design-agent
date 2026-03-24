"""
main.py — FastAPI application entry point
Provides:
  GET  /          → Web UI
  POST /run       → Start agent run (returns run_id)
  GET  /stream/{run_id} → SSE stream of progress logs
  GET  /result/{run_id} → Final result (topology, configs, tests, explanation)
"""
from __future__ import annotations
import asyncio
import uuid
import json
import subprocess
import sys
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel

from langchain_core.callbacks import AsyncCallbackHandler

import config
from graph.builder import get_graph
from graph.state import AgentState


class StreamToSSE(AsyncCallbackHandler):
    """Push LLM tokens to the SSE queue so the frontend can show streaming output."""

    def __init__(self, queue: asyncio.Queue):
        self.queue = queue
        self._buf = ""

    async def on_llm_new_token(self, token: str, **kwargs):
        self._buf += token
        # Push every ~80 chars or on newline to avoid flooding
        if len(self._buf) >= 80 or "\n" in token:
            await self.queue.put({"type": "token", "data": self._buf})
            self._buf = ""

    async def on_llm_end(self, *args, **kwargs):
        if self._buf:
            await self.queue.put({"type": "token", "data": self._buf})
            self._buf = ""
        await self.queue.put({"type": "token_end", "data": ""})


async def _ollama_health(base_url: str) -> bool:
    """Return True if Ollama HTTP API is reachable."""
    url = f"{base_url}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=3.0, trust_env=False) as c:
            r = await c.get(url)
            return r.status_code < 500
    except httpx.RequestError:
        return False


def _kill_ollama() -> None:
    """Kill any existing ollama processes so we can start fresh."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/IM", "ollama.exe", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            # Also kill ollama_llama_server / ollama runner if present
            subprocess.run(
                ["taskkill", "/IM", "ollama_llama_server.exe", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.run(["pkill", "-f", "ollama"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("[Ollama] killed existing process(es)")
    except Exception:
        pass


async def _start_ollama() -> None:
    """Start `ollama serve` as a detached background process."""
    if sys.platform == "win32":
        proc = subprocess.Popen(
            ["powershell", "-NonInteractive", "-Command",
             "Start-Process ollama -ArgumentList serve"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        _, stderr = await asyncio.to_thread(proc.communicate)
        if proc.returncode != 0:
            print(f"[Ollama] PowerShell error (exit={proc.returncode}): {stderr.decode().strip()}")
        else:
            print("[Ollama] spawn OK, waiting for HTTP ...")
    else:
        subprocess.Popen(["ollama", "serve"])


async def _abort_ollama_generation() -> None:
    """Force-stop GPU computation by unloading the model, then reload it."""
    if config.LLM_PROVIDER.lower() != "ollama":
        return
    base = config.OLLAMA_BASE_URL.rstrip("/").replace("localhost", "127.0.0.1")
    url = f"{base}/api/generate"
    try:
        async with httpx.AsyncClient(timeout=10.0, trust_env=False) as c:
            # Step 1: Unload model (stops all GPU computation immediately)
            await c.post(url, json={"model": config.LLM_MODEL, "keep_alive": 0})
            print("[Ollama] model unloaded — GPU computation stopped")
            # Step 2: Reload model so it's ready for next run
            await c.post(url, json={
                "model": config.LLM_MODEL,
                "prompt": "",
                "keep_alive": config.OLLAMA_KEEP_ALIVE,
                "options": {"num_predict": 0, "num_ctx": config.OLLAMA_NUM_CTX},
            })
            print("[Ollama] model reloaded into VRAM ✓")
    except Exception as e:
        print(f"[Ollama] abort failed: {e}")


async def _preload_model(base_url: str, model: str) -> None:
    """Send a minimal generate request to force Ollama to load model into VRAM."""
    url = f"{base_url}/api/generate"
    payload = {"model": model, "prompt": "hi", "stream": False,
               "keep_alive": config.OLLAMA_KEEP_ALIVE,
               "options": {"num_predict": 1, "num_ctx": config.OLLAMA_NUM_CTX}}
    print(f"[Ollama] preloading model '{model}' into VRAM ...")
    try:
        async with httpx.AsyncClient(timeout=120.0, trust_env=False) as c:
            r = await c.post(url, json=payload)
            if r.status_code < 400:
                print(f"[Ollama] model '{model}' loaded into VRAM ✓")
            else:
                print(f"[Ollama] preload returned {r.status_code}: {r.text[:200]}")
    except Exception as e:
        print(f"[Ollama] preload failed: {e}")


async def ensure_ollama_running() -> None:
    """Ensure Ollama is running and model is loaded (ollama provider only)."""
    if config.LLM_PROVIDER.lower() != "ollama":
        return

    base = config.OLLAMA_BASE_URL.rstrip("/").replace("localhost", "127.0.0.1")

    # 1. Check if already reachable
    if await _ollama_health(base):
        print("[Ollama] already running ✓")
    else:
        # 2. Kill stale process (may hold port without serving)
        _kill_ollama()
        await asyncio.sleep(2)

        # 3. Start fresh
        print("[Ollama] starting `ollama serve` ...")
        await _start_ollama()

        # 4. Wait until ready
        for i in range(30):
            await asyncio.sleep(1)
            if await _ollama_health(base):
                print(f"[Ollama] ready after {i+1}s ✓")
                break
        else:
            print("[Ollama] ⚠️  still not ready after 30s — proceeding anyway")
            return

    # 5. Preload model into VRAM
    await _preload_model(base, config.LLM_MODEL)

# ── In-memory run store (replace with Redis for production) ──
_runs: dict[str, dict] = {}   # run_id → {state, done, queue}


class RunRequest(BaseModel):
    requirement: str


async def _check_eveng() -> None:
    """Check EVE-NG connectivity at startup. Raise if unreachable."""
    url = f"{config.EVENG_HOST.rstrip('/')}/api/auth/login"
    print(f"[EVE-NG] checking connectivity to {config.EVENG_HOST} ...")
    try:
        async with httpx.AsyncClient(timeout=10.0, trust_env=False) as c:
            r = await c.post(url, json={
                "username": config.EVENG_USER,
                "password": config.EVENG_PASS,
                "html5": "-1",
            })
            if r.status_code == 200:
                print(f"[EVE-NG] connected OK \u2713")
                # logout
                cookies = r.cookies
                await c.get(
                    f"{config.EVENG_HOST.rstrip('/')}/api/auth/logout",
                    cookies=cookies,
                )
                return
            else:
                raise RuntimeError(
                    f"EVE-NG login failed (HTTP {r.status_code}): {r.text[:200]}"
                )
    except httpx.RequestError as e:
        raise RuntimeError(
            f"EVE-NG unreachable at {config.EVENG_HOST} - "
            f"please check EVENG_HOST in .env ({e})"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _check_eveng()
    await ensure_ollama_running()
    # Pre-compile graph on startup
    get_graph()
    yield


app = FastAPI(title="Network Design Agent", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/run")
async def start_run(body: RunRequest):
    """Start an agent run asynchronously, return run_id immediately."""
    run_id = str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue()
    _runs[run_id] = {"state": None, "done": False, "queue": queue}

    # Run graph in background task
    task = asyncio.create_task(_run_agent(run_id, body.requirement, queue))
    _runs[run_id]["task"] = task
    # Heartbeat task — sends elapsed time every 2s so UI doesn't appear frozen
    asyncio.create_task(_heartbeat(run_id, queue))
    return {"run_id": run_id}


async def _heartbeat(run_id: str, queue: asyncio.Queue):
    """Push elapsed-time events every 2s until the run finishes."""
    t0 = time.time()
    while not _runs.get(run_id, {}).get("done", True):
        elapsed = int(time.time() - t0)
        await queue.put({"type": "heartbeat", "data": {"elapsed": elapsed}})
        await asyncio.sleep(2)


async def _run_agent(run_id: str, requirement: str, queue: asyncio.Queue):
    """Execute the LangGraph agent and push log updates to SSE queue."""
    session_id = run_id
    initial_state: AgentState = {
        "requirement": requirement,
        "session_id": session_id,
        "structured_req": {},
        "topology": {},
        "available_templates": [],
        "lab_path": "",
        "node_map": {},
        "device_configs": {},
        "test_results": [],
        "test_passed": False,
        "retry_count": 0,
        "explanation": "",
        "log_stream": [],
        "error": None,
    }

    graph = get_graph()
    last_log_len = 0
    final_state = initial_state
    stream_cb = StreamToSSE(queue)

    try:
        # Stream graph execution node by node
        async for chunk in graph.astream(
            initial_state, stream_mode="values",
            config={"callbacks": [stream_cb]},
        ):
            final_state = chunk
            # Push any new log messages to SSE queue
            logs = chunk.get("log_stream", [])
            for msg in logs[last_log_len:]:
                await queue.put({"type": "log", "data": msg})
            last_log_len = len(logs)
    except asyncio.CancelledError:
        return
    except Exception as e:
        await queue.put({"type": "log", "data": f"❌ Agent异常: {e}"})
        final_state = {**final_state, "error": str(e)}

    _runs[run_id]["state"] = final_state
    _runs[run_id]["done"] = True
    await queue.put({"type": "done", "data": run_id})


@app.get("/stream/{run_id}")
async def stream_run(run_id: str):
    """SSE endpoint — streams log messages until agent completes."""
    run = _runs.get(run_id)
    if not run:
        return JSONResponse(status_code=404, content={"error": "run not found"})

    async def event_generator():
        queue = run["queue"]
        while True:
            item = await queue.get()
            yield {"event": item["type"], "data": json.dumps(item["data"])}
            if item["type"] in ("done", "cancelled"):
                break

    return EventSourceResponse(event_generator())


@app.post("/cancel/{run_id}")
async def cancel_run(run_id: str):
    """Cancel an in-progress agent run and stop GPU computation."""
    run = _runs.get(run_id)
    if not run:
        return JSONResponse(status_code=404, content={"error": "run not found"})
    if run["done"]:
        return JSONResponse(status_code=200, content={"status": "already done"})
    task = run.get("task")
    if task and not task.done():
        task.cancel()
    run["done"] = True
    await run["queue"].put({"type": "cancelled", "data": run_id})
    # Stop GPU computation in background (don't block the response)
    asyncio.create_task(_abort_ollama_generation())
    return {"status": "cancelled"}


@app.post("/stop-lab/{run_id}")
async def stop_lab(run_id: str):
    """Stop all EVE-NG nodes in the lab created by this run."""
    run = _runs.get(run_id)
    if not run:
        return JSONResponse(status_code=404, content={"error": "run not found"})
    state = run.get("state")
    if not state:
        return JSONResponse(status_code=400, content={"error": "no state available"})
    lab_path = state.get("lab_path", "")
    node_map = state.get("node_map", {})
    if not lab_path:
        return JSONResponse(status_code=400, content={"error": "no lab_path"})
    try:
        from eveng.client import EVENGClient
        async with EVENGClient() as eveng:
            for name, nid in node_map.items():
                try:
                    await eveng.stop_node(lab_path, nid)
                except Exception:
                    pass
        return {"status": "stopped", "lab_path": lab_path, "nodes": list(node_map.keys())}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.get("/result/{run_id}")
async def get_result(run_id: str):
    """Return the final agent state once done."""
    run = _runs.get(run_id)
    if not run:
        return JSONResponse(status_code=404, content={"error": "run not found"})
    if not run["done"]:
        return JSONResponse(status_code=202, content={"status": "running"})

    state = run["state"]
    return {
        "run_id": run_id,
        "topology": state.get("topology", {}),
        "device_configs": state.get("device_configs", {}),
        "test_results": state.get("test_results", []),
        "explanation": state.get("explanation", ""),
        "lab_path": state.get("lab_path", ""),
        "error": state.get("error"),
    }
