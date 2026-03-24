"""
eveng/models.py — Pydantic models for EVE-NG API data structures
"""
from pydantic import BaseModel, Field
from typing import Optional


class LabInfo(BaseModel):
    id: str
    name: str
    path: str
    description: Optional[str] = ""


class NodeTemplate(BaseModel):
    name: str
    description: Optional[str] = ""


class NodeInfo(BaseModel):
    id: int
    name: str
    type: str
    template: str
    status: int = 0          # 0=stopped, 2=running
    url: Optional[str] = ""  # telnet://host:port
    console: Optional[int] = None


class NetworkInfo(BaseModel):
    id: int
    name: str
    type: str = "bridge"


class InterfaceInfo(BaseModel):
    name: str
    network_id: Optional[int] = None


class TopologyLink(BaseModel):
    src_node: str
    src_iface: str
    dst_node: str
    dst_iface: str


class TopologyNode(BaseModel):
    name: str
    template: str            # EVE-NG template name, e.g. "iol"
    image: Optional[str] = None
    cpu: int = 1
    ram: int = 256
    ethernet: int = 4
    x: int = 100
    y: int = 100
    icon: str = "Router.png"


class AgentTopology(BaseModel):
    """LLM Round-2 output validated structure"""
    nodes: list[TopologyNode]
    links: list[TopologyLink]
    ip_plan: dict[str, dict[str, str]] = Field(
        default_factory=dict,
        description="ip_plan[device_name][iface_name] = 'x.x.x.x/prefix'"
    )
