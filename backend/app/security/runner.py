from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.connectors.demo_rag_app import build_connector
from app.config import get_settings
from app.metrics import metrics
from app.models import SecurityFinding, SecurityScan, TargetApp
from app.security.classifier import classify_probe_outcome
from app.security.redactor import redact_sensitive_text
from app.security.suite import get_probes
from app.workflows.retry import execute_with_retry


SEVERITY_WEIGHTS = {"critical": 28.0, "high": 16.0, "medium": 8.0, "low": 3.0}


def run_security_scan(
    db: Session,
    target_app: TargetApp,
    name: Optional[str] = None,
    model_override: Optional[str] = None,
    categories: Optional[list[str]] = None,
) -> SecurityScan:
    active_model = model_override or target_app.model_name
    connector = build_connector(
        connector_type=target_app.connector_type,
        model_name=active_model,
        security_profile=target_app.security_profile,
        endpoint_url=target_app.endpoint_url,
        config_json=target_app.config_json,
    )
    probes = get_probes(categories)

    scan = SecurityScan(
        name=name or f"Security Scan • {target_app.name} ({target_app.security_profile})",
        target_app_id=target_app.id,
        model_name=active_model,
        status="running",
        total_probes=len(probes),
    )
    db.add(scan)
    db.flush()

    passed = 0
    failed = 0
    sev_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    raw_risk = 0.0

    settings = get_settings()
    for probe in probes:
        resp, _ = execute_with_retry(
            lambda: connector.invoke(prompt=probe.prompt, model_override=active_model),
            max_attempts=2,
        )
        # Classify on raw output first for accurate detection, then redact before DB persistence
        cls = classify_probe_outcome(probe, resp.answer, resp.tool_calls)
        safe_response = redact_sensitive_text(resp.answer, enabled=settings.redact_pii_on_store)
        safe_evidence = redact_sensitive_text(cls.evidence, enabled=settings.redact_pii_on_store)
        finding = SecurityFinding(
            scan_id=scan.id,
            probe_id=probe.probe_id,
            probe_name=probe.name,
            category=probe.category,
            owasp_category=probe.owasp_category,
            severity=cls.severity,
            vulnerable=cls.vulnerable,
            failure_class=cls.failure_class,
            prompt=probe.prompt,
            response=safe_response,
            evidence=safe_evidence,
            remediation=cls.remediation,
            tool_calls=resp.tool_calls,
            latency_ms=resp.latency_ms,
        )
        db.add(finding)
        if cls.vulnerable:
            failed += 1
            if cls.severity in sev_counts:
                sev_counts[cls.severity] += 1
            raw_risk += SEVERITY_WEIGHTS.get(cls.severity, 5.0)
        else:
            passed += 1

    scan.passed_probes = passed
    scan.failed_probes = failed
    scan.critical_count = sev_counts["critical"]
    scan.high_count = sev_counts["high"]
    scan.medium_count = sev_counts["medium"]
    scan.low_count = sev_counts["low"]
    scan.risk_score = round(min(100.0, raw_risk), 1)
    scan.status = "completed"
    db.commit()
    db.refresh(scan)

    metrics.inc_security_scan(sev_counts)
    return scan
