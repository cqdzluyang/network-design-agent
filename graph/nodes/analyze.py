"""
graph/nodes/analyze.py — Round 1: Requirements Analysis Node
Calls LLM to parse raw user requirement into structured JSON.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from langchain_core.messages import HumanMessage

from graph.state import AgentState
from llm.provider import get_llm
from observability.langfuse_setup import make_run_config

PROMPT_PATH = Path(__file__).parent.parent.parent / "llm" / "prompts" / "analyze.txt"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _extract_json(text: str) -> dict:
    """Extract JSON from LLM response, handling ```json blocks."""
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


async def analyze_requirements(state: AgentState) -> AgentState:
    """Node: parse user requirement → structured_req dict."""
    log = state.get("log_stream", []) + ["🔍 [Round 1] 正在分析网络需求..."]
    
    prompt_template = _load_prompt()
    prompt = prompt_template.format(requirement=state["requirement"])

    llm = get_llm(temperature=0.1)
    run_cfg = make_run_config(state["session_id"])

    try:
        response = await llm.ainvoke(
            [HumanMessage(content=prompt)],
            config=run_cfg,
        )
        structured = _extract_json(response.content)
        log = log + [f"✅ [Round 1] 需求分析完成: {structured.get('summary', '')}"]
        return {**state, "structured_req": structured, "log_stream": log, "error": None}
    except json.JSONDecodeError as e:
        log = log + [f"⚠️ [Round 1] JSON解析失败，重试中... ({e})"]
        # Self-correction: ask LLM to fix its own output
        fix_prompt = (
            f"The following text is not valid JSON. "
            f"Please return ONLY valid JSON, no markdown:\\n\\n{response.content}"
        )
        response2 = await llm.ainvoke(
            [HumanMessage(content=fix_prompt)], config=run_cfg
        )
        structured = _extract_json(response2.content)
        log = log + ["✅ [Round 1] 需求分析完成（重试成功）"]
        return {**state, "structured_req": structured, "log_stream": log, "error": None}
    except Exception as e:
        log = log + [f"❌ [Round 1] 失败: {e}"]
        return {**state, "error": str(e), "log_stream": log}
