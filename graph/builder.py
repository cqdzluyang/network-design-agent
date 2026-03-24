"""
graph/builder.py — Assembles the LangGraph StateGraph
Defines all nodes, edges, and conditional routing logic.
"""
from __future__ import annotations
from langgraph.graph import StateGraph, END

from graph.state import AgentState
from graph.nodes.analyze import analyze_requirements
from graph.nodes.design import design_topology
from graph.nodes.build_eveng import build_in_eveng
from graph.nodes.config_gen import generate_configs
from graph.nodes.config_push import push_configs
from graph.nodes.tester import test_connectivity
from graph.nodes.fix import fix_configs
from graph.nodes.explainer import generate_explanation
import config


def _should_fix_or_explain(state: AgentState) -> str:
    """
    Conditional edge after test_connectivity:
    - If tests passed → go to explanation
    - If tests failed and retries remaining → go to fix_configs
    - If retries exhausted → go to explanation anyway (with failed results)
    """
    if state.get("test_passed"):
        return "generate_explanation"
    if state.get("retry_count", 0) < config.MAX_FIX_RETRIES:
        return "fix_configs"
    return "generate_explanation"   # Give up retrying, still generate report


def _check_error(state: AgentState) -> str:
    """Stop graph on unrecoverable error."""
    return "end" if state.get("error") else "continue"


def build_graph() -> StateGraph:
    """Build and compile the Network Design Agent state graph."""
    builder = StateGraph(AgentState)

    # ── Register all nodes ──────────────────────────────────
    builder.add_node("analyze_requirements", analyze_requirements)
    builder.add_node("design_topology", design_topology)
    builder.add_node("build_in_eveng", build_in_eveng)
    builder.add_node("generate_configs", generate_configs)
    builder.add_node("push_configs", push_configs)
    builder.add_node("test_connectivity", test_connectivity)
    builder.add_node("fix_configs", fix_configs)
    builder.add_node("generate_explanation", generate_explanation)

    # ── Entry point ──────────────────────────────────────────
    builder.set_entry_point("analyze_requirements")

    # ── Linear edges ─────────────────────────────────────────
    builder.add_edge("analyze_requirements", "design_topology")
    builder.add_edge("design_topology", "build_in_eveng")
    builder.add_edge("build_in_eveng", "generate_configs")
    builder.add_edge("generate_configs", "push_configs")
    builder.add_edge("push_configs", "test_connectivity")

    # ── Conditional edge: pass/fail/retry ────────────────────
    builder.add_conditional_edges(
        "test_connectivity",
        _should_fix_or_explain,
        {
            "fix_configs": "fix_configs",
            "generate_explanation": "generate_explanation",
        }
    )

    # ── Fix loop: re-push then re-test ───────────────────────
    builder.add_edge("fix_configs", "push_configs")

    # ── Terminal edge ─────────────────────────────────────────
    builder.add_edge("generate_explanation", END)

    return builder.compile()


# Singleton compiled graph
_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph
