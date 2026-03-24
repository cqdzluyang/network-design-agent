"""
graph/nodes/config_gen.py — Round 3: Config Generation Node
Calls LLM to generate per-device CLI startup configurations.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from langchain_core.messages import HumanMessage

from graph.state import AgentState
from llm.provider import get_llm
from observability.langfuse_setup import make_run_config

PROMPT_PATH = Path(__file__).parent.parent.parent / "llm" / "prompts" / "config_gen.txt"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _extract_json(text: str) -> dict:
    # 1. Strip <think> blocks first (qwen3 reasoning)
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    # 2. Try ```json ... ``` code block
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        text = m.group(1).strip()
    # 3. Find first { and use raw_decode to ignore trailing text
    idx = text.find("{")
    if idx != -1:
        decoder = json.JSONDecoder()
        obj, _ = decoder.raw_decode(text, idx)
        return obj
    return json.loads(text)


async def generate_configs(state: AgentState) -> AgentState:
    """Node: LLM generates per-device CLI configurations."""
    log = state.get("log_stream", []) + ["⚙️ [Round 3] LLM正在生成设备配置..."]

    topology = state.get("topology", {})
    structured_req = state.get("structured_req", {})
    protocols = structured_req.get("protocols", [])

    prompt_template = _load_prompt()
    prompt = prompt_template.format(
        topology=json.dumps(topology, ensure_ascii=False, indent=2),
        ip_plan=json.dumps(topology.get("ip_plan", {}), ensure_ascii=False, indent=2),
        protocols=", ".join(protocols) if protocols else "none",
    )

    llm = get_llm(temperature=0.1)
    run_cfg = make_run_config(state["session_id"])

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)], config=run_cfg)
        device_configs = _extract_json(response.content)
        # Normalize: LLMs often double-escape \n in JSON strings
        for k, v in device_configs.items():
            if isinstance(v, str):
                device_configs[k] = v.replace("\\n", "\n").replace("\\r", "")

        log = log + [
            f"\u2705 [Round 3] \u914d\u7f6e\u751f\u6210\u5b8c\u6210: {list(device_configs.keys())}"
        ]
        return {**state, "device_configs": device_configs, "log_stream": log, "error": None}
    except json.JSONDecodeError as e:
        log = log + [f"\u26a0 [Round 3] JSON\u89e3\u6790\u5931\u8d25\uff0c\u91cd\u8bd5\u4e2d... ({e})"]
        fix_prompt = (
            f"The following is not valid JSON. Return ONLY valid JSON dict, "
            f"no markdown:\\n\\n{response.content}"
        )
        response2 = await llm.ainvoke([HumanMessage(content=fix_prompt)], config=run_cfg)
        device_configs = _extract_json(response2.content)
        for k, v in device_configs.items():
            if isinstance(v, str):
                device_configs[k] = v.replace("\\n", "\n").replace("\\r", "")
        log = log + ["✅ [Round 3] 配置生成完成（重试成功）"]
        return {**state, "device_configs": device_configs, "log_stream": log, "error": None}
    except Exception as e:
        log = log + [f"❌ [Round 3] 配置生成失败: {e}"]
        return {**state, "error": str(e), "log_stream": log}
