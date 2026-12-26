from __future__ import annotations

import json
from typing import Any, Optional

from mcp_server.server import EvalGuardMCPServer


class EvalGuardMCPClient:
    """Connects to EvalGuardMCPServer via MCP JSON-RPC 2.0 messages and enforces RBAC roles."""

    def __init__(self, role: str = "evaluator", client_name: str = "evalguard-cli-client") -> None:
        self._server = EvalGuardMCPServer(actor_role=role, actor_name=client_name)
        self._next_id = 1

    def _send(self, method: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        return self._server.handle_request({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}})

    def initialize(self) -> dict[str, Any]:
        return self._send(
            "initialize",
            {"protocolVersion": "2024-11-05", "clientInfo": {"name": "evalguard-mcp-client", "version": "1.0.0"}},
        )

    def list_tools(self) -> list[dict[str, Any]]:
        resp = self._send("tools/list")
        return resp.get("result", {}).get("tools", [])

    def call_tool(self, name: str, arguments: Optional[dict[str, Any]] = None) -> tuple[bool, Any]:
        resp = self._send("tools/call", {"name": name, "arguments": arguments or {}})
        result = resp.get("result", {})
        is_error = bool(result.get("isError", False))
        text = result.get("content", [{}])[0].get("text", "")
        if is_error:
            return False, text
        try:
            return True, json.loads(text)
        except json.JSONDecodeError:
            return True, text


if __name__ == "__main__":
    client = EvalGuardMCPClient(role="viewer")
    print("INIT:", json.dumps(client.initialize(), indent=2))
    print("TOOLS:", [t["name"] for t in client.list_tools()])
    ok_apps, apps = client.call_tool("list_target_apps")
    print("viewer list_target_apps ->", ok_apps, apps)
    ok_eval, eval_err = client.call_tool("run_evaluation", {"target_app_id": "x", "dataset_version_id": "y"})
    print("viewer run_evaluation (expected denied) ->", ok_eval, eval_err)
