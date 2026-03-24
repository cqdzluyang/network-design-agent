"""
graph/nodes/design.py — Round 2: Topology Design Node
Fetches available EVE-NG templates then calls LLM to design topology + IP plan.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from langchain_core.messages import HumanMessage

from graph.state import AgentState
from llm.provider import get_llm
from observability.langfuse_setup import make_run_config
from eveng.client import EVENGClient

PROMPT_PATH = Path(__file__).parent.parent.parent / "llm" / "prompts" / "design.txt"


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


async def design_topology(state: AgentState) -> AgentState:
    """Node: fetch EVE-NG templates + call LLM to design topology."""
    log = state.get("log_stream", []) + ["🗺️ [Round 2] 正在查询EVE-NG可用设备模板..."]

    # Fetch available templates from EVE-NG
    templates = state.get("available_templates", [])
    if not templates:
        try:
            async with EVENGClient() as eveng:
                templates = await eveng.list_templates()
            log = log + [f"✅ 获取到 {len(templates)} 个设备模板: {', '.join(templates[:5])}..."]
        except Exception as e:
            log = log + [f"⚠️ 无法获取EVE-NG模板 ({e}), 使用默认模板"]
            templates = ["iol", "frr", "mikrotik"]

    log = log + ["🧠 [Round 2] LLM正在设计网络拓扑和IP规划..."]

    prompt_template = _load_prompt()
    prompt = prompt_template.format(
        structured_req=json.dumps(state["structured_req"], ensure_ascii=False, indent=2),
        available_templates=", ".join(templates),
    )

    llm = get_llm(temperature=0.1)
    run_cfg = make_run_config(state["session_id"])

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)], config=run_cfg)
        topology = _extract_json(response.content)
        node_count = len(topology.get("nodes", []))
        link_count = len(topology.get("links", []))
        log = log + [
            f"✅ [Round 2] 拓扑设计完成: {node_count} 个节点, {link_count} 条链路"
        ]
        return {
            **state,
            "topology": topology,
            "available_templates": templates,
            "log_stream": log,
            "error": None,
        }
    except json.JSONDecodeError as e:
        log = log + [f"⚠️ [Round 2] JSON解析失败，重试中... ({e})"]
        fix_prompt = (
            f"The following text is not valid JSON. "
            f"Please return ONLY valid JSON, no markdown:\n\n{response.content}"
        )
        response2 = await llm.ainvoke(
            [HumanMessage(content=fix_prompt)], config=run_cfg
        )
        topology = _extract_json(response2.content)
        node_count = len(topology.get("nodes", []))
        link_count = len(topology.get("links", []))
        log = log + [f"✅ [Round 2] 拓扑设计完成（重试成功）: {node_count} 个节点, {link_count} 条链路"]
        return {
            **state,
            "topology": topology,
            "available_templates": templates,
            "log_stream": log,
            "error": None,
        }
    except Exception as e:
        log = log + [f"❌ [Round 2] 拓扑设计失败: {e}"]
        return {**state, "error": str(e), "log_stream": log}
