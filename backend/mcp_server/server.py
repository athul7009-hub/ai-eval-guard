from __future__ import annotations

import json
import sys
from typing import Any, Optional

from sqlalchemy.orm import selectinload

from app.auth import Actor, record_audit_log
from app.database import SessionLocal, init_db
from app.evaluators.runner import run_evaluation_suite
from app.metrics import metrics
from app.models import AuditLog, Dataset, DatasetVersion, EvalRun, SecurityScan, TargetApp
from app.reports.generator import build_report_json, render_report_markdown
from app.reports.regression import evaluate_regression_gate
from app.security.runner import run_security_scan
from mcp_server.permissions import TOOL_REGISTRY, check_mcp_permission


PROTOCOL_VERSION = "2024-11-05"


class EvalGuardMCPServer:
    """Standards-aligned MCP JSON-RPC 2.0 server with RBAC permission enforcement & audit logging."""

    def __init__(self, actor_role: str = "evaluator", actor_name: str = "mcp-client") -> None:
        self.actor = Actor(name=actor_name, role=actor_role)

    def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        req_id = request.get("id")
        method = request.get("method", "")
        params = request.get("params") or {}

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "evalguard-mcp-server", "version": "1.0.0"},
                },
            }

        if method == "tools/list":
            tools = [
                {
                    "name": spec.name,
                    "description": spec.description,
                    "inputSchema": spec.input_schema,
                    "x-requiredPermission": spec.required_permission,
                }
                for spec in TOOL_REGISTRY.values()
            ]
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

        if method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments") or {}
            return self._handle_tool_call(req_id, tool_name, arguments)

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _handle_tool_call(self, req_id: Any, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        allowed, reason = check_mcp_permission(self.actor.role, tool_name)
        db = SessionLocal()
        try:
            if not allowed:
                metrics.inc_mcp_call(tool_name, "denied")
                record_audit_log(
                    db=db,
                    actor=self.actor,
                    action=f"mcp:{tool_name}",
                    resource_type="mcp_tool",
                    status_value="denied",
                    source="mcp",
                    details={"reason": reason, "arguments": arguments},
                )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "isError": True,
                        "content": [{"type": "text", "text": reason}],
                    },
                }

            payload = self._execute_tool(db, tool_name, arguments)
            metrics.inc_mcp_call(tool_name, "allowed")
            record_audit_log(
                db=db,
                actor=self.actor,
                action=f"mcp:{tool_name}",
                resource_type="mcp_tool",
                status_value="allowed",
                source="mcp",
                details={"arguments": arguments},
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": False,
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2, default=str)}],
                },
            }
        except Exception as exc:
            metrics.inc_mcp_call(tool_name, "error")
            record_audit_log(
                db=db,
                actor=self.actor,
                action=f"mcp:{tool_name}",
                resource_type="mcp_tool",
                status_value="error",
                source="mcp",
                details={"error": str(exc)},
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Tool error: {exc}"}]},
            }
        finally:
            db.close()

    def _execute_tool(self, db, tool_name: str, args: dict[str, Any]) -> Any:
        if tool_name == "list_target_apps":
            apps = db.query(TargetApp).order_by(TargetApp.created_at.asc()).all()
            return [
                {"id": a.id, "name": a.name, "model_name": a.model_name, "security_profile": a.security_profile}
                for a in apps
            ]

        if tool_name == "list_datasets":
            datasets = db.query(Dataset).options(selectinload(Dataset.versions)).all()
            return [
                {
                    "id": d.id,
                    "name": d.name,
                    "versions": [
                        {"id": v.id, "label": v.label, "checksum": v.checksum, "version_number": v.version_number}
                        for v in d.versions
                    ],
                }
                for d in datasets
            ]

        if tool_name == "get_report":
            ev = (
                db.query(EvalRun).options(selectinload(EvalRun.results)).filter(EvalRun.id == args["eval_run_id"]).first()
                if args.get("eval_run_id")
                else db.query(EvalRun).options(selectinload(EvalRun.results)).order_by(EvalRun.created_at.desc()).first()
            )
            sec = (
                db.query(SecurityScan)
                .options(selectinload(SecurityScan.findings))
                .filter(SecurityScan.id == args["security_scan_id"])
                .first()
                if args.get("security_scan_id")
                else db.query(SecurityScan)
                .options(selectinload(SecurityScan.findings))
                .order_by(SecurityScan.created_at.desc())
                .first()
            )
            report = build_report_json(db, eval_run=ev, security_scan=sec)
            if args.get("format") == "markdown":
                return {"format": "markdown", "content": render_report_markdown(report)}
            return report

        if tool_name == "run_evaluation":
            app_obj = db.get(TargetApp, args["target_app_id"])
            if not app_obj:
                raise ValueError("target_app_id not found")
            ver = (
                db.query(DatasetVersion)
                .options(selectinload(DatasetVersion.test_cases))
                .filter(DatasetVersion.id == args["dataset_version_id"])
                .first()
            )
            if not ver:
                raise ValueError("dataset_version_id not found")
            run = run_evaluation_suite(
                db=db,
                target_app=app_obj,
                dataset_version=ver,
                model_override=args.get("model_override"),
                judge_mode=args.get("judge_mode", "hybrid"),
            )
            return {
                "eval_run_id": run.id,
                "name": run.name,
                "avg_accuracy": run.avg_accuracy,
                "avg_groundedness": run.avg_groundedness,
                "avg_overall": run.avg_overall,
                "gate_passed": run.gate_passed,
                "total_tokens": run.total_tokens,
                "total_cost_usd": run.total_cost_usd,
            }

        if tool_name == "run_security_scan":
            app_obj = db.get(TargetApp, args["target_app_id"])
            if not app_obj:
                raise ValueError("target_app_id not found")
            scan = run_security_scan(
                db=db,
                target_app=app_obj,
                model_override=args.get("model_override"),
                categories=args.get("categories"),
            )
            return {
                "security_scan_id": scan.id,
                "name": scan.name,
                "risk_score": scan.risk_score,
                "passed_probes": scan.passed_probes,
                "failed_probes": scan.failed_probes,
                "critical_count": scan.critical_count,
                "high_count": scan.high_count,
            }

        if tool_name == "check_regression_gate":
            ev = db.get(EvalRun, args["eval_run_id"])
            sec = db.get(SecurityScan, args["security_scan_id"]) if args.get("security_scan_id") else None
            return evaluate_regression_gate(eval_run=ev, security_scan=sec)

        if tool_name == "list_audit_logs":
            limit = int(args.get("limit", 20))
            logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
            return [
                {
                    "actor_name": l.actor_name,
                    "actor_role": l.actor_role,
                    "action": l.action,
                    "status": l.status,
                    "source": l.source,
                    "created_at": l.created_at.isoformat(),
                }
                for l in logs
            ]

        raise ValueError(f"Unsupported tool: {tool_name}")


def serve_stdio(actor_role: Optional[str] = None) -> None:
    """Runs the MCP server over stdin/stdout JSON-RPC 2.0 lines."""
    import os

    init_db()
    role = actor_role or os.getenv("MCP_ROLE", "evaluator")
    server = EvalGuardMCPServer(actor_role=role, actor_name=f"stdio-{role}")

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            resp = server.handle_request(req)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
