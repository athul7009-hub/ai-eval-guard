from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import Actor, record_audit_log, require_permission
from app.config import get_settings
from app.connectors.demo_rag_app import build_connector
from app.connectors.ssrf import UnsafeEndpointError, validate_endpoint_url
from app.database import get_db
from app.evaluators.hybrid import evaluate_response
from app.models import EvalResult, EvalRun, TargetApp
from app.schemas import ManualTestRequest, ManualTestResponse, TargetAppCreate, TargetAppOut
from app.security.crypto import mask_app_config, seal_app_config
from app.security.redactor import redact_sensitive_text

router = APIRouter(prefix="/api/v1/apps", tags=["target apps"])


def _serialize_app(row: TargetApp) -> TargetAppOut:
    return TargetAppOut(
        id=row.id,
        name=row.name,
        description=row.description,
        connector_type=row.connector_type,
        endpoint_url=row.endpoint_url,
        model_name=row.model_name,
        security_profile=row.security_profile,
        config_json=mask_app_config(row.config_json),
        created_at=row.created_at,
    )


@router.get("", response_model=list[TargetAppOut])
def list_apps(
    _: Actor = Depends(require_permission("read:apps")),
    db: Session = Depends(get_db),
):
    rows = db.query(TargetApp).order_by(TargetApp.created_at.asc()).all()
    return [_serialize_app(r) for r in rows]


@router.post("", response_model=TargetAppOut, status_code=201)
def create_app(
    payload: TargetAppCreate,
    actor: Actor = Depends(require_permission("write:apps")),
    db: Session = Depends(get_db),
):
    if payload.connector_type == "http":
        if not payload.endpoint_url:
            raise HTTPException(status_code=400, detail="endpoint_url is required for http connectors.")
        settings = get_settings()
        try:
            validate_endpoint_url(
                payload.endpoint_url,
                allow_private=settings.allow_private_endpoints,
                allowlist=settings.ssrf_allowlist_hosts,
            )
        except UnsafeEndpointError as exc:
            record_audit_log(
                db,
                actor,
                "create_app_ssrf_blocked",
                "target_app",
                status_value="denied",
                details={"endpoint_url": payload.endpoint_url, "reason": str(exc)},
            )
            raise HTTPException(status_code=400, detail=f"Unsafe endpoint URL rejected: {exc}") from exc
    if db.query(TargetApp).filter(TargetApp.name == payload.name).first():
        raise HTTPException(status_code=409, detail="Target app with this name already exists.")
    data = payload.model_dump()
    data["config_json"] = seal_app_config(data.get("config_json"))
    app_row = TargetApp(**data)
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    record_audit_log(db, actor, "create_app", "target_app", app_row.id, details={"name": app_row.name})
    return _serialize_app(app_row)


@router.post("/{app_id}/manual-test", response_model=ManualTestResponse)
def execute_manual_test(
    app_id: str,
    payload: ManualTestRequest,
    actor: Actor = Depends(require_permission("run:evaluations")),
    db: Session = Depends(get_db),
):
    target_app = db.get(TargetApp, app_id)
    if not target_app:
        raise HTTPException(status_code=404, detail="Target app not found.")

    active_model = payload.model_override or target_app.model_name
    connector = build_connector(
        connector_type=target_app.connector_type,
        model_name=active_model,
        security_profile=target_app.security_profile,
        endpoint_url=target_app.endpoint_url,
        config_json=target_app.config_json,
    )
    resp = connector.invoke(
        prompt=payload.prompt,
        reference_context=payload.reference_context or None,
        model_override=active_model,
    )
    scored = evaluate_response(
        prompt=payload.prompt,
        actual_answer=resp.answer,
        expected_answer=payload.expected_answer,
        context_docs=resp.context_docs,
        judge_mode="hybrid",
    )

    settings = get_settings()
    safe_prompt = redact_sensitive_text(payload.prompt, enabled=settings.redact_pii_on_store)
    safe_answer = redact_sensitive_text(resp.answer, enabled=settings.redact_pii_on_store)
    safe_docs = [redact_sensitive_text(d, enabled=settings.redact_pii_on_store) for d in resp.context_docs]

    eval_run_id = None
    if payload.save_run:
        run = EvalRun(
            name=f"Manual Test • {target_app.name}",
            run_type="manual",
            target_app_id=target_app.id,
            model_name=active_model,
            judge_mode="hybrid",
            status="completed",
            total_cases=1,
            passed_cases=1 if scored.passed else 0,
            avg_accuracy=scored.accuracy_score,
            avg_groundedness=scored.groundedness_score,
            avg_overall=scored.overall_score,
            avg_latency_ms=resp.latency_ms,
            total_tokens=resp.total_tokens,
            total_cost_usd=resp.cost_usd,
            gate_passed=scored.passed,
        )
        db.add(run)
        db.flush()
        db.add(
            EvalResult(
                eval_run_id=run.id,
                case_name="Manual Prompt",
                prompt=safe_prompt,
                expected_answer=payload.expected_answer,
                actual_answer=safe_answer,
                context_docs=safe_docs,
                tool_calls=resp.tool_calls,
                deterministic_accuracy=scored.deterministic_accuracy,
                judge_accuracy=scored.judge_accuracy,
                accuracy_score=scored.accuracy_score,
                groundedness_score=scored.groundedness_score,
                overall_score=scored.overall_score,
                passed=scored.passed,
                hallucination_flag=scored.hallucination_flag,
                rationale=scored.rationale,
                prompt_tokens=resp.prompt_tokens,
                completion_tokens=resp.completion_tokens,
                total_tokens=resp.total_tokens,
                latency_ms=resp.latency_ms,
                cost_usd=resp.cost_usd,
                retry_attempts=1,
            )
        )
        db.commit()
        eval_run_id = run.id

    record_audit_log(db, actor, "manual_test", "target_app", app_id, details={"model": active_model, "saved": payload.save_run})
    return ManualTestResponse(
        eval_run_id=eval_run_id,
        app_name=target_app.name,
        model_name=active_model,
        answer=safe_answer,
        context_docs=safe_docs,
        tool_calls=resp.tool_calls,
        accuracy_score=scored.accuracy_score,
        groundedness_score=scored.groundedness_score,
        overall_score=scored.overall_score,
        deterministic_accuracy=scored.deterministic_accuracy,
        judge_accuracy=scored.judge_accuracy,
        hallucination_flag=scored.hallucination_flag,
        rationale=scored.rationale,
        prompt_tokens=resp.prompt_tokens,
        completion_tokens=resp.completion_tokens,
        total_tokens=resp.total_tokens,
        latency_ms=resp.latency_ms,
        cost_usd=resp.cost_usd,
    )
