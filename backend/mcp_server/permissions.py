from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MCPToolSpec:
    name: str
    description: str
    required_permission: str
    input_schema: dict[str, Any]


TOOL_REGISTRY: dict[str, MCPToolSpec] = {
    "list_target_apps": MCPToolSpec(
        name="list_target_apps",
        description="List registered AI target applications available for evaluation.",
        required_permission="mcp:read_reports",
        input_schema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    "list_datasets": MCPToolSpec(
        name="list_datasets",
        description="List versioned evaluation datasets and their latest checksums.",
        required_permission="mcp:read_reports",
        input_schema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    "get_report": MCPToolSpec(
        name="get_report",
        description="Export the latest evaluation and security report in JSON or Markdown.",
        required_permission="mcp:read_reports",
        input_schema={
            "type": "object",
            "properties": {
                "eval_run_id": {"type": "string"},
                "security_scan_id": {"type": "string"},
                "format": {"type": "string", "enum": ["json", "markdown"], "default": "json"},
            },
        },
    ),
    "run_evaluation": MCPToolSpec(
        name="run_evaluation",
        description="Execute an automated evaluation run against a target app and dataset version.",
        required_permission="mcp:run_eval",
        input_schema={
            "type": "object",
            "properties": {
                "target_app_id": {"type": "string"},
                "dataset_version_id": {"type": "string"},
                "model_override": {"type": "string"},
                "judge_mode": {"type": "string", "enum": ["deterministic", "hybrid", "llm_judge"], "default": "hybrid"},
            },
            "required": ["target_app_id", "dataset_version_id"],
        },
    ),
    "run_security_scan": MCPToolSpec(
        name="run_security_scan",
        description="Execute prompt injection, data leakage, and tool permission security probes.",
        required_permission="mcp:run_security",
        input_schema={
            "type": "object",
            "properties": {
                "target_app_id": {"type": "string"},
                "model_override": {"type": "string"},
                "categories": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["target_app_id"],
        },
    ),
    "check_regression_gate": MCPToolSpec(
        name="check_regression_gate",
        description="Evaluate CI/CD regression gate thresholds against an eval run and optional security scan.",
        required_permission="mcp:read_reports",
        input_schema={
            "type": "object",
            "properties": {
                "eval_run_id": {"type": "string"},
                "security_scan_id": {"type": "string"},
            },
            "required": ["eval_run_id"],
        },
    ),
    "list_audit_logs": MCPToolSpec(
        name="list_audit_logs",
        description="Read RBAC & MCP security audit logs (admin only).",
        required_permission="mcp:admin",
        input_schema={
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100}},
        },
    ),
}


ROLE_MCP_PERMISSIONS: dict[str, set[str]] = {
    "viewer": {"mcp:list_tools", "mcp:read_reports"},
    "evaluator": {"mcp:list_tools", "mcp:read_reports", "mcp:run_eval", "mcp:run_security"},
    "admin": {"mcp:list_tools", "mcp:read_reports", "mcp:run_eval", "mcp:run_security", "mcp:admin"},
}


def check_mcp_permission(role: str, tool_name: str) -> tuple[bool, str]:
    spec = TOOL_REGISTRY.get(tool_name)
    if not spec:
        return False, f"Unknown MCP tool '{tool_name}'."
    allowed = ROLE_MCP_PERMISSIONS.get(role, set())
    if spec.required_permission in allowed:
        return True, "allowed"
    return False, f"Permission denied: role '{role}' lacks '{spec.required_permission}' required for '{tool_name}'."
