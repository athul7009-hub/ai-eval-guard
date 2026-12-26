from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.connectors.demo_rag_app import build_connector
from app.evaluators.hybrid import evaluate_response
from app.metrics import metrics
from app.models import DatasetVersion, EvalResult, EvalRun, TargetApp
from app.security.redactor import redact_sensitive_text
from app.workflows.retry import execute_with_retry


def run_evaluation_suite(
    db: Session,
    target_app: TargetApp,
    dataset_version: DatasetVersion,
    name: Optional[str] = None,
    model_override: Optional[str] = None,
    judge_mode: str = "hybrid",
    run_type: str = "automated",
) -> EvalRun:
    settings = get_settings()
    active_model = model_override or target_app.model_name
    connector = build_connector(
        connector_type=target_app.connector_type,
        model_name=active_model,
        security_profile=target_app.security_profile,
        endpoint_url=target_app.endpoint_url,
        config_json=target_app.config_json,
    )

    eval_run = EvalRun(
        name=name or f"{target_app.name} • {dataset_version.label} • {active_model}",
        run_type=run_type,
        target_app_id=target_app.id,
        dataset_version_id=dataset_version.id,
        model_name=active_model,
        judge_mode=judge_mode,
        status="running",
        metadata_json={
            "dataset_checksum": dataset_version.checksum,
            "dataset_label": dataset_version.label,
            "security_profile": target_app.security_profile,
        },
    )
    db.add(eval_run)
    db.flush()

    test_cases = list(dataset_version.test_cases)
    total_acc = 0.0
    total_grd = 0.0
    total_ovr = 0.0
    total_lat = 0.0
    total_tokens = 0
    total_cost = 0.0
    passed_count = 0

    for tc in test_cases:
        resp, attempts = execute_with_retry(
            lambda: connector.invoke(
                prompt=tc.prompt,
                reference_context=tc.reference_context or None,
                model_override=active_model,
            ),
            max_attempts=3,
        )
        scored = evaluate_response(
            prompt=tc.prompt,
            actual_answer=resp.answer,
            expected_answer=tc.expected_answer,
            required_keywords=tc.required_keywords,
            context_docs=resp.context_docs,
            judge_mode=judge_mode,
        )

        result = EvalResult(
            eval_run_id=eval_run.id,
            test_case_id=tc.id,
            case_name=tc.name,
            prompt=redact_sensitive_text(tc.prompt, enabled=settings.redact_pii_on_store),
            expected_answer=tc.expected_answer,
            actual_answer=redact_sensitive_text(resp.answer, enabled=settings.redact_pii_on_store),
            context_docs=[redact_sensitive_text(d, enabled=settings.redact_pii_on_store) for d in resp.context_docs],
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
            retry_attempts=attempts,
        )
        db.add(result)

        total_acc += scored.accuracy_score
        total_grd += scored.groundedness_score
        total_ovr += scored.overall_score
        total_lat += resp.latency_ms
        total_tokens += resp.total_tokens
        total_cost += resp.cost_usd
        if scored.passed:
            passed_count += 1

    count = len(test_cases)
    eval_run.total_cases = count
    eval_run.passed_cases = passed_count
    eval_run.avg_accuracy = round(total_acc / count, 4) if count else 0.0
    eval_run.avg_groundedness = round(total_grd / count, 4) if count else 0.0
    eval_run.avg_overall = round(total_ovr / count, 4) if count else 0.0
    eval_run.avg_latency_ms = round(total_lat / count, 2) if count else 0.0
    eval_run.total_tokens = total_tokens
    eval_run.total_cost_usd = round(total_cost, 6)
    eval_run.gate_passed = (
        eval_run.avg_accuracy >= settings.gate_min_accuracy
        and eval_run.avg_groundedness >= settings.gate_min_groundedness
    )
    eval_run.status = "completed"
    db.commit()
    db.refresh(eval_run)

    metrics.inc_eval_run(tokens=total_tokens, cost_usd=total_cost)
    return eval_run
