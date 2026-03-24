"""
graph/nodes/config_push.py — Config Push Node
Pushes per-device CLI configs via EVE-NG telnet console.
API startup-config push doesn't work reliably for IOL nodes,
so we paste configs directly into the running console.
"""
from __future__ import annotations
import asyncio
from graph.state import AgentState
from eveng.client import EVENGClient
from eveng.console import push_config_via_console


async def push_configs(state: AgentState) -> AgentState:
    """Node: push device_configs to each EVE-NG node via telnet console."""
    log = state.get("log_stream", []) + ["📤 [CONSOLE_PUSH] 开始通过控制台推送配置..."]

    lab_path = state.get("lab_path", "")
    node_map = state.get("node_map", {})
    device_configs = state.get("device_configs", {})

    if not lab_path or not node_map or not device_configs:
        return {**state, "error": "Missing lab_path/node_map/device_configs", "log_stream": log}

    try:
        # Get console URLs for each node (keyed by EVE-NG name which may have suffix)
        async with EVENGClient() as eveng:
            nodes_info = await eveng.get_nodes(lab_path)
        # Build lookup by node_id (node_map has original_name → node_id)
        id_to_info = {ni.id: ni for ni in nodes_info.values()}

        for device_name, cfg_text in device_configs.items():
            nid = node_map.get(device_name)
            node_info = id_to_info.get(nid) if nid else None
            if not node_info or not node_info.url:
                log = log + [f"   ⚠️ 跳过 {device_name}: 无控制台URL"]
                continue

            success = await push_config_via_console(
                console_url=node_info.url,
                config_text=cfg_text,
                device_type="cisco_ios",
            )
            if success:
                log = log + [f"   \u2705 [CFG_OK] {device_name}"]
            else:
                log = log + [f"   ❌ [CFG_FAIL] {device_name}"]

        # Wait for OSPF / routing protocol convergence
        log = log + ["⏳ 等待协议收敛 (20s)..."]
        await asyncio.sleep(20)

        log = log + ["✅ [配置下发] 所有配置推送完成"]
        return {**state, "log_stream": log, "error": None}
    except Exception as e:
        log = log + [f"❌ [配置下发] 失败: {e}"]
        return {**state, "error": str(e), "log_stream": log}
