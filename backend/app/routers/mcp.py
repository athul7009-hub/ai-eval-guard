from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import Actor, get_current_actor
from mcp_server.permissions import TOOL_REGISTRY
from mcp_server.server import EvalGuardMCPServer

router = APIRouter(prefix="/api/v1/mcp", tags=["mcp integration"])


class MCPCallRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


@router.get("/tools")
def list_mcp_tools(actor: Actor = Depends(get_current_actor)):
    server = EvalGuardMCPServer(actor_role=actor.role, actor_name=actor.name)
    tools = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    return {"actor_role": actor.role, "tools": tools}


@router.post("/call")
def call_mcp_tool(payload: MCPCallRequest, actor: Actor = Depends(get_current_actor)):
    server = EvalGuardMCPServer(actor_role=actor.role, actor_name=actor.name)
    rpc_resp = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": payload.tool_name, "arguments": payload.arguments},
        }
    )
    result = rpc_resp.get("result", {})
    return {
        "tool_name": payload.tool_name,
        "actor_role": actor.role,
        "is_error": bool(result.get("isError", False)),
        "response": result.get("content", [{}])[0].get("text", ""),
        "required_permission": TOOL_REGISTRY.get(payload.tool_name).required_permission
        if payload.tool_name in TOOL_REGISTRY
        else "unknown",
    }
