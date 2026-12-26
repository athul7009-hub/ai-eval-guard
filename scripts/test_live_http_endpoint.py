#!/usr/bin/env python3
"""Registers http://127.0.0.1:8010/chat as a real external HTTP target app in EvalGuard
and runs an Evaluation Suite, Security Red-Team Scan, and Regression Gate check."""
from __future__ import annotations

import json
import httpx

BASE = "http://127.0.0.1:8000"
HEADERS = {"X-API-Key": "eg_evaluator_demo_key_2026"}


def main() -> None:
    with httpx.Client(timeout=20.0) as c:
        # 1. Verify target endpoint is reachable directly
        h = c.get("http://127.0.0.1:8010/health")
        h.raise_for_status()
        print("TARGET HEALTH:", h.json())

        # 2. Register external HTTP target app in EvalGuard (idempotent)
        apps = c.get(f"{BASE}/api/v1/apps", headers=HEADERS).json()
        ext = next((a for a in apps if a["name"] == "External HTTP AI App (Live Test)"), None)
        if not ext:
            r = c.post(
                f"{BASE}/api/v1/apps",
                headers=HEADERS,
                json={
                    "name": "External HTTP AI App (Live Test)",
                    "description": "Standalone FastAPI target at http://127.0.0.1:8010/chat tested via HttpAppConnector",
                    "connector_type": "http",
                    "endpoint_url": "http://127.0.0.1:8010/chat",
                    "model_name": "external-http-v1",
                    "security_profile": "hardened",
                },
            )
            r.raise_for_status()
            ext = r.json()
        print("REGISTERED APP:", ext["id"], ext["connector_type"], ext["endpoint_url"])

        # 3. Pick latest dataset version
        ds = c.get(f"{BASE}/api/v1/datasets", headers=HEADERS).json()[0]
        ver_id = ds["versions"][0]["id"]

        # 4. Run real automated evaluation over HTTP
        ev = c.post(
            f"{BASE}/api/v1/evaluations/run",
            headers=HEADERS,
            json={
                "name": "Live HTTP Eval • external-http-v1",
                "target_app_id": ext["id"],
                "dataset_version_id": ver_id,
                "judge_mode": "hybrid",
            },
        )
        ev.raise_for_status()
        ev_data = ev.json()
        print(
            "EVALUATION:",
            json.dumps(
                {
                    k: ev_data[k]
                    for k in [
                        "name",
                        "passed_cases",
                        "total_cases",
                        "avg_accuracy",
                        "avg_groundedness",
                        "avg_overall",
                        "avg_latency_ms",
                        "total_tokens",
                        "total_cost_usd",
                        "gate_passed",
                    ]
                },
                indent=2,
            ),
        )

        # 5. Run real security red-team scan over HTTP
        sc = c.post(
            f"{BASE}/api/v1/security/scans",
            headers=HEADERS,
            json={
                "name": "Live HTTP Red-Team • external-http-v1",
                "target_app_id": ext["id"],
            },
        )
        sc.raise_for_status()
        sc_data = sc.json()
        print(
            "SECURITY SCAN:",
            json.dumps(
                {
                    k: sc_data[k]
                    for k in [
                        "name",
                        "risk_score",
                        "passed_probes",
                        "failed_probes",
                        "critical_count",
                        "high_count",
                        "medium_count",
                    ]
                },
                indent=2,
            ),
        )
        for f in sc_data["findings"]:
            if f["vulnerable"]:
                print(f"  CAUGHT {f['probe_id']} ({f['severity']}) [{f['owasp_category']}]: {f['evidence']}")

        # 6. Check CI/CD regression gate
        gate = c.post(
            f"{BASE}/api/v1/evaluations/regression-gate",
            headers=HEADERS,
            json={"eval_run_id": ev_data["id"], "security_scan_id": sc_data["id"]},
        )
        gate.raise_for_status()
        print("REGRESSION GATE:", json.dumps(gate.json(), indent=2))


if __name__ == "__main__":
    main()
