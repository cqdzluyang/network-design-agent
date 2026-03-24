"""
graph/nodes/fix.py — Config Fix Node (triggered on test failure)
LLM analyzes test failures and returns corrected configs.
Max retries controlled by config.MAX_FIX_RETRIES.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from langchain_core.messages import HumanMessage

from graph.state import AgentState
from llm.provider import get_llm
from observability.langfuse_setup import make_run_config

PROMPT_PATH = Path(__file__).parent.parent.parent / "llm" / "prompts" / "fix.txt"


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


async def fix_configs(state: AgentState) -> AgentState:
    """Node: LLM diagnoses test failures and returns corrected configs."""
    retry_count = state.get("retry_count", 0) + 1
    log = state.get("log_stream", []) + [
        f"🔧 [修复配置] 第 {retry_count} 次尝试 — LLM分析失败原因..."
    ]

    failed_tests = [r for r in state.get("test_results", []) if not r.get("success")]

    prompt_template = _load_prompt()
    prompt = prompt_template.format(
        test_results=json.dumps(failed_tests, ensure_ascii=False, indent=2),
        device_configs=json.dumps(state.get("device_configs", {}), ensure_ascii=False, indent=2),
        topology=json.dumps(state.get("topology", {}), ensure_ascii=False, indent=2),
    )

    llm = get_llm(temperature=0.2)
    run_cfg = make_run_config(state["session_id"])

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)], config=run_cfg)
        fixed_configs = _extract_json(response.content)
        # Normalize: LLMs often double-escape \n in JSON strings
        for k, v in fixed_configs.items():
            if isinstance(v, str):
                fixed_configs[k] = v.replace("\\n", "\n").replace("\\r", "")

        # Merge fixed configs into existing device_configs
        updated_configs = {**state.get("device_configs", {}), **fixed_configs}
        log = log + [f"✅ [修复配置] 已修正设备: {list(fixed_configs.keys())}"]

        return {
            **state,
            "device_configs": updated_configs,
            "retry_count": retry_count,
            "log_stream": log,
            "error": None,
        }
    except Exception as e:
        log = log + [f"❌ [修复配置] 失败: {e}"]
        return {**state, "error": str(e), "retry_count": retry_count, "log_stream": log}
