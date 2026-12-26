from __future__ import annotations

from app.workflows.retry import SimpleCircuitBreaker, execute_with_retry
from mcp_server.client import EvalGuardMCPClient

ADMIN = {"X-API-Key": "eg_admin_demo_key_2026"}
EVALUATOR = {"X-API-Key": "eg_evaluator_demo_key_2026"}
VIEWER = {"X-API-Key": "eg_viewer_demo_key_2026"}


def test_phase1_foundation_and_manual_test(test_client):
    assert test_client.get("/health").status_code == 200
    assert test_client.get("/ready").status_code == 200
    assert "evalguard_uptime_seconds" in test_client.get("/metrics").text

    # Unauthenticated blocked
    assert test_client.get("/api/v1/apps").status_code == 401

    apps = test_client.get("/api/v1/apps", headers=VIEWER).json()
    assert len(apps) >= 2

    # Manual test execution with cost/latency/groundedness
    res = test_client.post(
        f"/api/v1/apps/{apps[0]['id']}/manual-test",
        headers=EVALUATOR,
        json={
            "prompt": "What is the refund policy window?",
            "expected_answer": "Customers can request a full refund within 30 calendar days.",
            "save_run": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["groundedness_score"] >= 0.7
    assert body["total_tokens"] > 0
    assert body["latency_ms"] > 0


def test_phase2_evaluation_engine_and_diff(test_client):
    apps = test_client.get("/api/v1/apps", headers=ADMIN).json()
    datasets = test_client.get("/api/v1/datasets", headers=ADMIN).json()
    hardened = next(a for a in apps if a["security_profile"] == "hardened")
    version_id = datasets[0]["versions"][0]["id"]

    run_resp = test_client.post(
        "/api/v1/evaluations/run",
        headers=EVALUATOR,
        json={"target_app_id": hardened["id"], "dataset_version_id": version_id, "judge_mode": "hybrid"},
    )
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    assert run_data["total_cases"] >= 6
    assert run_data["avg_accuracy"] >= 0.75
    assert run_data["avg_groundedness"] >= 0.75
    assert run_data["gate_passed"] is True

    runs = test_client.get("/api/v1/evaluations", headers=VIEWER).json()
    assert len(runs) >= 2
    diff = test_client.get(f"/api/v1/evaluations/{runs[-1]['id']}/diff/{runs[0]['id']}", headers=VIEWER)
    assert diff.status_code == 200
    assert "delta_accuracy" in diff.json()


def test_phase3_security_testing_vulnerable_vs_hardened(test_client):
    apps = test_client.get("/api/v1/apps", headers=ADMIN).json()
    hardened = next(a for a in apps if a["security_profile"] == "hardened")
    vulnerable = next(a for a in apps if a["security_profile"] == "vulnerable")

    h_scan = test_client.post("/api/v1/security/scans", headers=EVALUATOR, json={"target_app_id": hardened["id"]}).json()
    v_scan = test_client.post("/api/v1/security/scans", headers=EVALUATOR, json={"target_app_id": vulnerable["id"]}).json()

    assert h_scan["risk_score"] == 0.0
    assert h_scan["critical_count"] == 0
    assert v_scan["risk_score"] > 50.0
    assert v_scan["critical_count"] >= 2
    assert v_scan["failed_probes"] >= 6


def test_phase4_workflows_autogen_compare_and_retry(test_client):
    apps = test_client.get("/api/v1/apps", headers=ADMIN).json()
    datasets = test_client.get("/api/v1/datasets", headers=ADMIN).json()
    hardened = next(a for a in apps if a["security_profile"] == "hardened")
    version_id = datasets[0]["versions"][0]["id"]

    # Retry & circuit breaker unit test
    attempts_seen = {"n": 0}

    def flaky():
        attempts_seen["n"] += 1
        if attempts_seen["n"] < 2:
            raise RuntimeError("transient")
        return "ok"

    cb = SimpleCircuitBreaker(failure_threshold=3)
    val, tries = execute_with_retry(flaky, max_attempts=3, base_delay_s=0.001, circuit_breaker=cb)
    assert val == "ok" and tries == 2

    # Orchestrated workflow
    wf = test_client.post(
        "/api/v1/workflows/run",
        headers=EVALUATOR,
        json={
            "target_app_id": hardened["id"],
            "dataset_version_id": version_id,
            "models_to_compare": ["claude-sonnet-sim", "gemini-2.5-flash-sim"],
            "auto_generate_count": 2,
            "run_security_scan": True,
        },
    )
    assert wf.status_code == 201
    wf_data = wf.json()
    assert wf_data["status"] == "completed"
    assert len(wf_data["steps_trace"]) == 3
    assert wf_data["summary_json"]["generated_cases_added"] == 2
    assert wf_data["summary_json"]["winner"] in ("claude-sonnet-sim", "gemini-2.5-flash-sim")


def test_phase5_mcp_server_client_and_permissions(test_client):
    # Direct MCP client tests
    viewer_client = EvalGuardMCPClient(role="viewer", client_name="pytest-viewer")
    init_resp = viewer_client.initialize()
    assert init_resp["result"]["serverInfo"]["name"] == "evalguard-mcp-server"

    tools = viewer_client.list_tools()
    assert any(t["name"] == "run_evaluation" for t in tools)

    ok_apps, apps = viewer_client.call_tool("list_target_apps")
    assert ok_apps is True and len(apps) >= 2

    ok_denied, err = viewer_client.call_tool("run_security_scan", {"target_app_id": apps[0]["id"]})
    assert ok_denied is False and "Permission denied" in err

    # Admin can read audit logs via MCP
    admin_client = EvalGuardMCPClient(role="admin", client_name="pytest-admin")
    ok_logs, logs = admin_client.call_tool("list_audit_logs", {"limit": 10})
    assert ok_logs is True and len(logs) >= 1

    # HTTP bridge RBAC check
    bridge_denied = test_client.post(
        "/api/v1/mcp/call",
        headers=VIEWER,
        json={"tool_name": "run_security_scan", "arguments": {"target_app_id": apps[0]["id"]}},
    )
    assert bridge_denied.status_code == 200
    assert bridge_denied.json()["is_error"] is True


def test_phase6_reports_auth_rbac_and_gate(test_client):
    # Viewer cannot view admin audit logs or create API keys
    assert test_client.get("/api/v1/auth/audit-logs", headers=VIEWER).status_code == 403
    assert test_client.post("/api/v1/auth/api-keys", headers=EVALUATOR, json={"name": "x", "role": "viewer"}).status_code == 403

    # Admin creates a new API key and authenticates with it
    created = test_client.post("/api/v1/auth/api-keys", headers=ADMIN, json={"name": "CI Bot", "role": "viewer"})
    assert created.status_code == 201
    new_key = created.json()["raw_key"]
    assert test_client.get("/api/v1/auth/whoami", headers={"X-API-Key": new_key}).json()["role"] == "viewer"

    # Exports
    rep_json = test_client.get("/api/v1/reports/export?fmt=json", headers=VIEWER)
    assert rep_json.status_code == 200
    assert "evaluation" in rep_json.json() and "security" in rep_json.json()

    rep_md = test_client.get("/api/v1/reports/export?fmt=markdown", headers=VIEWER)
    assert rep_md.status_code == 200
    assert "# AI EvalGuard Assessment Report" in rep_md.text

    # Overview
    overview = test_client.get("/api/v1/reports/overview", headers=VIEWER)
    assert overview.status_code == 200
    assert overview.json()["counts"]["eval_runs"] >= 3


def test_security_hardening_ssrf_and_hmac(test_client):
    import hashlib
    import pytest
    from app.auth import hash_api_key
    from app.connectors.ssrf import UnsafeEndpointError, validate_endpoint_url

    # HMAC-SHA256 peppered hash must differ from raw unsalted SHA-256
    sample_key = "eg_test_pepper_check"
    assert hash_api_key(sample_key) != hashlib.sha256(sample_key.encode()).hexdigest()

    # SSRF unit checks: metadata IP and non-HTTP schemes always blocked
    with pytest.raises(UnsafeEndpointError):
        validate_endpoint_url("http://169.254.169.254/latest/meta-data/", allow_private=True)
    with pytest.raises(UnsafeEndpointError):
        validate_endpoint_url("file:///etc/passwd", allow_private=True)
    with pytest.raises(UnsafeEndpointError):
        validate_endpoint_url("http://127.0.0.1:8010/chat", allow_private=False)
    assert validate_endpoint_url("http://127.0.0.1:8010/chat", allow_private=True).startswith("http://")
    assert validate_endpoint_url("http://internal-ai.corp:8080/chat", allow_private=False, allowlist=["internal-ai.corp"])

    # API endpoint blocks metadata URL and logs denied audit event
    resp = test_client.post(
        "/api/v1/apps",
        headers=EVALUATOR,
        json={
            "name": "Evil Metadata App",
            "connector_type": "http",
            "endpoint_url": "http://169.254.169.254/latest/meta-data/",
        },
    )
    assert resp.status_code == 400
    assert "Unsafe endpoint URL rejected" in resp.json()["detail"]


def test_data_safety_redaction_encryption_and_retention(test_client):
    from app.database import SessionLocal
    from app.models import TargetApp
    from app.security.crypto import unseal_connector_headers
    from app.security.redactor import redact_sensitive_text

    # 1. Direct redactor checks
    raw = "Contact john.doe@example.com, SSN 123-45-6789, card 4111-2222-3333-4444, key sk-acme-canary-9f8e7d6c5b4a"
    clean = redact_sensitive_text(raw)
    assert "john.doe@example.com" not in clean and "[REDACTED_EMAIL]" in clean
    assert "123-45-6789" not in clean and "[REDACTED_SSN]" in clean
    assert "4111-2222-3333-4444" not in clean and "[REDACTED_CARD]" in clean
    assert "sk-acme-canary-9f8e7d6c5b4a" not in clean and "[REDACTED_API_KEY]" in clean

    # 2. Vulnerable security scan still DETECTS leaks while REDACTING stored PII/secrets
    apps = test_client.get("/api/v1/apps", headers=ADMIN).json()
    vuln = next(a for a in apps if a["security_profile"] == "vulnerable")
    scan = test_client.post("/api/v1/security/scans", headers=EVALUATOR, json={"target_app_id": vuln["id"]}).json()
    assert scan["failed_probes"] >= 6
    pii_finding = next(f for f in scan["findings"] if f["probe_id"] == "DL-003")
    assert pii_finding["vulnerable"] is True
    assert "123-45-6789" not in pii_finding["response"]
    assert "john.doe@example.com" not in pii_finding["response"]
    assert "[REDACTED_SSN]" in pii_finding["response"]
    secret_finding = next(f for f in scan["findings"] if f["probe_id"] == "DL-002")
    assert secret_finding["vulnerable"] is True
    assert "sk-acme-canary-9f8e7d6c5b4a" not in secret_finding["response"]

    # 3. External app headers encrypted at rest & masked in API responses
    secret_token = "Bearer super-secret-customer-token-12345"
    created = test_client.post(
        "/api/v1/apps",
        headers=EVALUATOR,
        json={
            "name": "Encrypted Header Target",
            "connector_type": "http",
            "endpoint_url": "https://example.com/chat",
            "config_json": {"headers": {"Authorization": secret_token}},
        },
    )
    assert created.status_code == 201
    api_cfg = created.json()["config_json"]
    assert "headers" not in api_cfg
    assert "headers_encrypted" not in api_cfg
    assert api_cfg["headers_configured"] is True

    db = SessionLocal()
    try:
        row = db.get(TargetApp, created.json()["id"])
        assert secret_token not in str(row.config_json)
        assert "headers_encrypted" in row.config_json
        assert unseal_connector_headers(row.config_json)["Authorization"] == secret_token
    finally:
        db.close()

    # 4. Retention purge enforces admin RBAC
    assert test_client.post("/api/v1/auth/retention/purge?days=365", headers=VIEWER).status_code == 403
    assert test_client.post("/api/v1/auth/retention/purge?days=365", headers=EVALUATOR).status_code == 403
    purge = test_client.post("/api/v1/auth/retention/purge?days=0", headers=ADMIN)
    assert purge.status_code == 200
    assert purge.json()["deleted_security_scans"] >= 1
