"""
eveng/client.py — EVE-NG REST API client
Wraps all lab/node/network/config operations with typed responses.
"""
from __future__ import annotations
import httpx
import asyncio
import re
import time
from typing import Optional
from .models import (
    LabInfo, NodeInfo, NodeTemplate,
    NetworkInfo, TopologyNode, TopologyLink
)
import config


class EVENGAPIError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"[EVE-NG {status}] {message}")
        self.status = status


class EVENGClient:
    """Async EVE-NG REST API client with session cookie management."""

    def __init__(self):
        self.base = config.EVENG_HOST.rstrip("/")
        self.client = httpx.AsyncClient(timeout=30)
        self._logged_in = False

    # ── Auth ─────────────────────────────────────────────────────────

    async def login(self):
        r = await self.client.post(
            f"{self.base}/api/auth/login",
            json={"username": config.EVENG_USER, "password": config.EVENG_PASS,
                  "html5": "-1"},
        )
        self._raise(r)
        self._logged_in = True

    async def logout(self):
        await self.client.get(f"{self.base}/api/auth/logout")
        self._logged_in = False

    # ── Labs ──────────────────────────────────────────────────────────

    async def create_lab(self, name: str, description: str = "") -> str:
        """Create a new lab, return lab path."""
        r = await self.client.post(f"{self.base}/api/labs", json={
            "path": "/",
            "name": name,
            "version": "1",
            "author": "network-agent",
            "description": description,
            "body": ""
        })
        self._raise(r)
        # EVE-NG returns the lab path like "/name.unl"
        data = r.json().get("data", {})
        # Lab path used for subsequent calls
        return f"/{name}.unl"

    async def delete_lab(self, lab_path: str):
        encoded = httpx.URL(f"{self.base}/api/labs{lab_path}").path
        r = await self.client.delete(f"{self.base}/api/labs{lab_path}")
        self._raise(r)

    async def start_lab(self, lab_path: str):
        """Start all nodes in a lab (tries bulk first, falls back to per-node)."""
        r = await self.client.get(f"{self.base}/api/labs{lab_path}/start")
        if r.status_code in (200, 201):
            return
        # Bulk start not supported — start each node individually
        print(f"[EVE-NG DEBUG] bulk start_lab failed ({r.status_code}), starting nodes individually")
        nodes = await self.get_nodes(lab_path)
        for name, node in nodes.items():
            if node.status != 2:  # not already running
                await self.start_node(lab_path, node.id)
                print(f"[EVE-NG DEBUG] started node {name} (id={node.id})")

    async def stop_lab(self, lab_path: str):
        r = await self.client.get(f"{self.base}/api/labs{lab_path}/stop")
        self._raise(r)

    # ── Templates ────────────────────────────────────────────────────

    async def list_templates(self) -> list[str]:
        r = await self.client.get(f"{self.base}/api/list/templates/")
        self._raise(r)
        return list(r.json().get("data", {}).keys())

    # ── Nodes ─────────────────────────────────────────────────────────

    async def add_node(self, lab_path: str, node: TopologyNode) -> int:
        """Add a node to a lab, return its integer node_id."""
        payload = {
            "type": "qemu" if node.template == "qemu" else "iol",
            "template": node.template,
            "name": node.name,
            "left": node.x,
            "top": node.y,
            "icon": node.icon,
            "cpu": node.cpu,
            "ram": node.ram,
            "ethernet": node.ethernet,
            "serial": 0,
            "delay": 0,
            "console": "telnet",
        }
        if node.image:
            payload["image"] = node.image
        r = await self.client.post(
            f"{self.base}/api/labs{lab_path}/nodes", json=payload
        )
        self._raise(r)
        return r.json()["data"]["id"]

    async def get_nodes(self, lab_path: str) -> dict[str, NodeInfo]:
        r = await self.client.get(f"{self.base}/api/labs{lab_path}/nodes")
        self._raise(r)
        result = {}
        for nid, nd in (r.json().get("data") or {}).items():
            result[nd["name"]] = NodeInfo(
                id=int(nid), name=nd["name"],
                type=nd.get("type", ""),
                template=nd.get("template", ""),
                status=nd.get("status", 0),
                url=nd.get("url", ""),
            )
        return result

    async def start_node(self, lab_path: str, node_id: int):
        r = await self.client.get(
            f"{self.base}/api/labs{lab_path}/nodes/{node_id}/start"
        )
        self._raise(r)

    async def stop_node(self, lab_path: str, node_id: int):
        r = await self.client.get(
            f"{self.base}/api/labs{lab_path}/nodes/{node_id}/stop"
        )
        self._raise(r)

    async def wait_for_nodes_running(
        self, lab_path: str, node_ids: list[int],
        timeout: int = config.NODE_START_TIMEOUT
    ):
        """Poll until all specified nodes are running (status=2)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            nodes = await self.get_nodes(lab_path)
            running_ids = {n.id for n in nodes.values() if n.status == 2}
            if all(nid in running_ids for nid in node_ids):
                return
            await asyncio.sleep(3)
        raise TimeoutError(
            f"Nodes {node_ids} did not reach running state within {timeout}s"
        )

    # ── Networks & Links ──────────────────────────────────────────────

    async def add_network(self, lab_path: str, name: str,
                          net_type: str = "bridge") -> int:
        payload = {"name": name, "type": net_type, "left": 200, "top": 200, "visibility": 1}
        print(f"[EVE-NG DEBUG] add_network POST payload: {payload}")
        r = await self.client.post(
            f"{self.base}/api/labs{lab_path}/networks", json=payload
        )
        print(f"[EVE-NG DEBUG] add_network response status={r.status_code} body={r.text[:500]}")
        self._raise(r)
        body = r.json()
        data = body.get("data")
        # EVE-NG PRO: {"data": {"id": 1}}
        if isinstance(data, dict) and "id" in data:
            net_id = int(data["id"])
            print(f"[EVE-NG DEBUG] parsed net_id={net_id} (from data.id)")
            return net_id
        # EVE-NG Community: ID embedded in message "Network has been created (1)."
        msg = body.get("message", "")
        m = re.search(r"\((\d+)\)", msg)
        if m:
            net_id = int(m.group(1))
            print(f"[EVE-NG DEBUG] parsed net_id={net_id} (from message)")
            return net_id
        raise EVENGAPIError(500, f"Cannot parse network ID from: {body}")

    async def hide_network(self, lab_path: str, net_id: int):
        """Hide a network so it appears as a direct line instead of a switch icon."""
        r = await self.client.put(
            f"{self.base}/api/labs{lab_path}/networks/{net_id}",
            json={"visibility": 0}
        )
        self._raise(r)

    async def connect_interface(
        self, lab_path: str, node_id: int,
        iface_index: int, net_id: int
    ):
        """Connect node interface (by index) to a network."""
        url = f"{self.base}/api/labs{lab_path}/nodes/{node_id}/interfaces"
        payload = {str(iface_index): int(net_id)}
        print(f"[EVE-NG DEBUG] connect_interface PUT {url}")
        print(f"[EVE-NG DEBUG]   node_id={node_id} iface_index={iface_index} net_id={net_id} payload={payload}")
        r = await self.client.put(url, json=payload)
        print(f"[EVE-NG DEBUG]   response status={r.status_code} body={r.text[:300]}")
        self._raise(r)

    # ── Configs ───────────────────────────────────────────────────────

    async def push_config(self, lab_path: str, node_id: int, config_text: str):
        """Push startup config to a node."""
        r = await self.client.put(
            f"{self.base}/api/labs{lab_path}/configs/{node_id}",
            json={"id": node_id, "data": config_text}
        )
        self._raise(r)

    async def get_config(self, lab_path: str, node_id: int) -> str:
        r = await self.client.get(
            f"{self.base}/api/labs{lab_path}/nodes/{node_id}/config"
        )
        self._raise(r)
        return r.json().get("data", "")

    # ── Topology ──────────────────────────────────────────────────────

    async def get_topology(self, lab_path: str) -> dict:
        r = await self.client.get(f"{self.base}/api/labs{lab_path}/topology")
        self._raise(r)
        return r.json().get("data", {})

    # ── Helpers ───────────────────────────────────────────────────────

    def _raise(self, r: httpx.Response):
        if r.status_code not in (200, 201):
            try:
                msg = r.json().get("message", r.text)
            except Exception:
                msg = r.text
            raise EVENGAPIError(r.status_code, msg)

    async def __aenter__(self):
        await self.login()
        return self

    async def __aexit__(self, *args):
        await self.logout()
        await self.client.aclose()
