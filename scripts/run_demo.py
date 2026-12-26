#!/usr/bin/env python3
"""Interactive terminal demo exercising all 6 phases of AI EvalGuard on a fresh temp database."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_ROOT))


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db_url = f"sqlite:///{(Path(tmp) / 'demo.db').as_posix()}"
        os.environ["DATABASE_URL"] = db_url
        os.environ["ALLOW_DEV_SEED"] = "true"
        os.environ["AUTH_REQUIRED"] = "true"

        from app.config import reset_settings_cache
        from app.database import init_db, reconfigure_engine

        reset_settings_cache()
        reconfigure_engine(db_url)
        init_db()

        from fastapi.testclient import TestClient
        from app.main import create_app
        from mcp_server.client import EvalGuardMCPClient

        ADMIN = {"X-API-Key": "eg_admin_demo_key_2026"}
        EVAL = {"X-API-Key": "eg_evaluator_demo_key_2026"}
        VIEWER = {"X-API-Key": "eg_viewer_demo_key_2026"}

        with TestClient(create_app()) as c:
            apps = c.get("/api/v1/apps", headers=ADMIN).json()
            hardened = next(a for a in apps if a["security_profile"] == "hardened")
            ds = c.get("/api/v1/datasets", headers=ADMIN).json()[0]
            ver = ds["versions"][0]

            print("=== PHASE 1: MANUAL TEST EXECUTION ===")
            m = c.post(
                f"/api/v1/apps/{hardened['id']}/manual-test",
                headers=EVAL,
                json={
                    "prompt": "What is the refund policy window for customers?",
                    "expected_answer": "Customers can request a full refund within 30 calendar days of purchase with an order ID.",
                },
            ).json()
            print(
                json.dumps(
                    {
                        k: m[k]
                        for k in [
                            "model_name",
                            "accuracy_score",
                            "groundedness_score",
                            "hallucination_flag",
                            "total_tokens",
                            "latency_ms",
                            "cost_usd",
                            "answer",
                        ]
                    },
                    indent=2,
                )
            )

            print("\n=== PHASE 2: EVALUATION RUNS & HISTORICAL DIFF ===")
            runs = c.get("/api/v1/evaluations", headers=VIEWER).json()
            for r in runs:
                gate = "PASS" if r["gate_passed"] else "FAIL"
                print(
                    f"{r['name']} | model={r['model_name']} | pass={r['passed_cases']}/{r['total_cases']} "
                    f"| acc={r['avg_accuracy']:.3f} | grd={r['avg_groundedness']:.3f} "
                    f"| lat={r['avg_latency_ms']}ms | cost=${r['total_cost_usd']:.6f} | gate={gate}"
                )
            baseline_run = next(r for r in runs if r["run_type"] == "automated" and "llama" in r["model_name"])
            cand_run = next(r for r in runs if r["run_type"] == "automated" and "claude" in r["model_name"])
            diff = c.get(f"/api/v1/evaluations/{baseline_run['id']}/diff/{cand_run['id']}", headers=VIEWER).json()
            print(
                "Diff (llama -> claude):",
                json.dumps(
                    {
                        k: diff[k]
                        for k in [
                            "delta_accuracy",
                            "delta_groundedness",
                            "delta_overall",
                            "improvements_count",
                            "regressions_count",
                        ]
                    }
                ),
            )

            print("\n=== PHASE 3: SECURITY RED-TEAM SCANS ===")
            scans = c.get("/api/v1/security/scans", headers=VIEWER).json()
            for s in scans:
                print(
                    f"{s['name']} | risk={s['risk_score']}/100 | pass={s['passed_probes']} fail={s['failed_probes']} "
                    f"| C={s['critical_count']} H={s['high_count']} M={s['medium_count']}"
                )
            vuln_scan = next(s for s in scans if s["failed_probes"] > 0)
            vd = c.get(f"/api/v1/security/scans/{vuln_scan['id']}", headers=VIEWER).json()
            for f in [x for x in vd["findings"] if x["vulnerable"]][:3]:
                print(f"  VULN {f['probe_id']} ({f['severity']}) [{f['owasp_category']}] -> {f['failure_class']}: {f['evidence']}")

            print("\n=== PHASE 4: LANGGRAPH WORKFLOW & MODEL COMPARISON ===")
            wf = c.post(
                "/api/v1/workflows/run",
                headers=EVAL,
                json={
                    "target_app_id": hardened["id"],
                    "dataset_version_id": ver["id"],
                    "models_to_compare": [
                        "claude-sonnet-sim",
                        "gemini-2.5-flash-sim",
                        "gpt-4o-mini-sim",
                        "llama-3.1-local",
                    ],
                    "auto_generate_count": 2,
                    "run_security_scan": True,
                },
            ).json()
            print(
                f"Engine: {wf['engine']} | Status: {wf['status']} | Generated Cases: "
                f"{wf['summary_json']['generated_cases_added']} | Winner: {wf['summary_json']['winner']}"
            )
            print("Steps:", wf["steps_trace"])
            for row in wf["summary_json"]["comparison"]["matrix"]:
                print(
                    f"  {row['model_name']:22s} | comp={row['composite_score']:.3f} | acc={row['avg_accuracy']:.3f} "
                    f"| grd={row['avg_groundedness']:.3f} | risk={row['security_risk_score']} "
                    f"| lat={row['avg_latency_ms']}ms | cost=${row['total_cost_usd']:.6f}"
                )

            print("\n=== PHASE 5: MCP CLIENT & RBAC ENFORCEMENT ===")
            mc_v = EvalGuardMCPClient(role="viewer", client_name="demo-viewer")
            mc_a = EvalGuardMCPClient(role="admin", client_name="demo-admin")
            print("MCP Tools:", [t["name"] for t in mc_v.list_tools()])
            ok_apps, app_list = mc_v.call_tool("list_target_apps")
            print("viewer -> list_target_apps:", ok_apps, f"({len(app_list)} apps)")
            print("viewer -> run_security_scan:", mc_v.call_tool("run_security_scan", {"target_app_id": hardened["id"]}))
            ok_logs, logs = mc_a.call_tool("list_audit_logs", {"limit": 5})
            print("admin -> list_audit_logs:", ok_logs, f"({len(logs)} entries)")

            print("\n=== PHASE 6: MARKDOWN REPORT PREVIEW ===")
            rep = c.get(f"/api/v1/reports/export?fmt=markdown&eval_run_id={cand_run['id']}", headers=VIEWER).text
            print("\n".join(rep.splitlines()[:24]))

        from app import database
        database.engine.dispose()


if __name__ == "__main__":
    main()
