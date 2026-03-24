"""
graph/nodes/tester.py — Connectivity Testing Node
Runs ping tests via EVE-NG Telnet consoles and records results.
"""
from __future__ import annotations
import asyncio
from graph.state import AgentState
from eveng.client import EVENGClient
from eveng.console import ping_via_console


def _infer_device_type(template: str) -> str:
    t = template.lower()
    if "iol" in t or "cisco" in t or "vios" in t:
        return "cisco_ios"
    if "frr" in t or "vyos" in t or "linux" in t:
        return "frr"
    if "mikrotik" in t or "chr" in t:
        return "mikrotik"
    return "cisco_ios"


def _build_test_pairs(topology: dict, node_info: dict) -> list[dict]:
    """Build ping test pairs from links in topology."""
    tests = []
    ip_plan = topology.get("ip_plan", {})
    seen = set()
    for link in topology.get("links", []):
        src = link["src_node"]
        dst = link["dst_node"]
        pair_key = tuple(sorted([src, dst]))
        if pair_key in seen:
            continue
        seen.add(pair_key)

        # src pings dst's interface IP
        dst_iface_ips = ip_plan.get(dst, {})
        src_iface_ips = ip_plan.get(src, {})

        # Get the first IP of the linked interface
        dst_ip = next(
            (v.split("/")[0] for k, v in dst_iface_ips.items()
             if link["dst_iface"] in k or k in link["dst_iface"]),
            None
        )
        if not dst_ip:
            # Fall back to first IP in dst
            dst_ip = next(
                (v.split("/")[0] for v in dst_iface_ips.values()), None
            )
        if dst_ip:
            tests.append({
                "src": src,
                "dst": dst,
                "dst_ip": dst_ip,
            })
    return tests


async def test_connectivity(state: AgentState) -> AgentState:
    """Node: run ping tests from each device to its neighbors."""
    log = state.get("log_stream", []) + ["🔬 [连通测试] 开始ping连通性测试..."]

    lab_path = state.get("lab_path", "")
    node_map = state.get("node_map", {})
    topology = state.get("topology", {})

    try:
        # Get node info (including console URLs)
        async with EVENGClient() as eveng:
            nodes_info = await eveng.get_nodes(lab_path)
        # Build lookup by node_id (node_map has original_name → node_id)
        id_to_info = {ni.id: ni for ni in nodes_info.values()}

        test_pairs = _build_test_pairs(topology, nodes_info)
        if not test_pairs:
            log = log + ["⚠️ 没有找到可测试的链路"]
            return {**state, "test_results": [], "test_passed": True, "log_stream": log}

        results = []
        all_passed = True

        for test in test_pairs:
            src_name = test["src"]
            nid = node_map.get(src_name)
            node_info = id_to_info.get(nid) if nid else None
            if not node_info or not node_info.url:
                log = log + [f"   ⚠️ 跳过 {src_name}: 无控制台URL"]
                continue

            template = node_info.template
            device_type = _infer_device_type(template)

            log = log + [f"   📡 {src_name} → ping {test['dst_ip']} ({test['dst']})"]

            result = await ping_via_console(
                console_url=node_info.url,
                dst_ip=test["dst_ip"],
                device_type=device_type,
            )
            result["src"] = src_name
            result["dst"] = test["dst"]
            results.append(result)

            if result["success"]:
                log = log + [f"   ✅ {src_name} → {test['dst']} ({test['dst_ip']}): 成功"]
            else:
                log = log + [
                    f"   ❌ {src_name} → {test['dst']} ({test['dst_ip']}): 失败 — {result['detail']}"
                ]
                all_passed = False

        status = "✅ 全部通过" if all_passed else "❌ 部分测试失败"
        log = log + [f"[连通测试] 结果: {status} ({len(results)} 项测试)"]

        return {
            **state,
            "test_results": results,
            "test_passed": all_passed,
            "log_stream": log,
            "error": None,
        }
    except Exception as e:
        log = log + [f"❌ [连通测试] 异常: {e}"]
        return {**state, "error": str(e), "log_stream": log, "test_passed": False}
