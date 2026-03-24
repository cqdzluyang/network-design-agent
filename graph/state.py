"""
graph/state.py — LangGraph AgentState definition
This TypedDict flows through every node in the graph.
"""
from __future__ import annotations
from typing import TypedDict, Optional


class AgentState(TypedDict):
    # ── Input ───────────────────────────────────────────────
    requirement: str            # Raw user requirement text
    session_id: str             # Unique run ID (for Langfuse)

    # ── Round 1: Requirements analysis ──────────────────────
    structured_req: dict        # {devices[], protocols[], subnets[], constraints[]}

    # ── Round 2: Topology design ────────────────────────────
    topology: dict              # {nodes[], links[], ip_plan{}}
    available_templates: list   # EVE-NG templates fetched before Round 2

    # ── EVE-NG lab state ────────────────────────────────────
    lab_path: str               # e.g. "/my-lab-20260320.unl"
    node_map: dict              # {node_name: eveng_node_id (int)}

    # ── Round 3: Config generation ──────────────────────────
    device_configs: dict        # {device_name: "CLI config string"}

    # ── Connectivity tests ──────────────────────────────────
    test_results: list          # [{src, dst, dst_ip, success, detail}, ...]
    test_passed: bool
    retry_count: int            # How many fix_configs retries so far

    # ── Round 5: Explanation ────────────────────────────────
    explanation: str            # Final Markdown report in Chinese

    # ── Streaming progress ──────────────────────────────────
    log_stream: list            # List of progress message strings (for SSE)

    # ── Error handling ──────────────────────────────────────
    error: Optional[str]
