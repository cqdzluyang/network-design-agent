"""
graph/nodes/explainer.py — Round 5: Explanation Generator Node
LLM generates a comprehensive Chinese Markdown explanation report.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from langchain_core.messages import HumanMessage

from graph.state import AgentState
from llm.provider import get_llm
from observability.langfuse_setup import make_run_config

PROMPT_PATH = Path(__file__).parent.parent.parent / "llm" / "prompts" / "explain.txt"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


async def generate_explanation(state: AgentState) -> AgentState:
    """Node: generate final Chinese explanation report."""
    log = state.get("log_stream", []) + ["📝 [Round 5] 生成最终解释报告..."]

    prompt_template = _load_prompt()
    prompt = prompt_template.format(
        requirement=state.get("requirement", ""),
        topology=json.dumps(state.get("topology", {}), ensure_ascii=False, indent=2),
        device_configs=json.dumps(state.get("device_configs", {}), ensure_ascii=False, indent=2),
        test_results=json.dumps(state.get("test_results", []), ensure_ascii=False, indent=2),
    )

    llm = get_llm(temperature=0.3)
    run_cfg = make_run_config(state["session_id"])

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)], config=run_cfg)
        # Strip think blocks from explanation
        explanation = re.sub(
            r"<think>[\s\S]*?</think>", "", response.content, flags=re.IGNORECASE
        ).strip()

        log = log + ["✅ [Round 5] 解释报告生成完成！"]
        log = log + ["🎉 Agent 运行完成！"]
        return {**state, "explanation": explanation, "log_stream": log, "error": None}
    except Exception as e:
        log = log + [f"❌ [Round 5] 报告生成失败: {e}"]
        return {**state, "error": str(e), "log_stream": log}
