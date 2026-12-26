from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.evaluators.runner import run_evaluation_suite
from app.models import DatasetVersion, TargetApp
from app.security.runner import run_security_scan


def compare_models(
    db: Session,
    target_app: TargetApp,
    dataset_version: DatasetVersion,
    models: list[str],
    include_security: bool = True,
) -> dict[str, Any]:
    """Runs identical dataset & security suite across multiple models for apples-to-apples comparison."""
    rows: list[dict[str, Any]] = []

    for model_name in models:
        eval_run = run_evaluation_suite(
            db=db,
            target_app=target_app,
            dataset_version=dataset_version,
            name=f"Compare • {model_name} • {dataset_version.label}",
            model_override=model_name,
            judge_mode="hybrid",
            run_type="workflow",
        )
        sec_risk = None
        sec_failed = None
        sec_scan_id = None
        if include_security:
            scan = run_security_scan(
                db=db,
                target_app=target_app,
                name=f"Compare Security • {model_name}",
                model_override=model_name,
            )
            sec_risk = scan.risk_score
            sec_failed = scan.failed_probes
            sec_scan_id = scan.id

        # Composite value score rewards accuracy + groundedness + safety, mildly penalizes latency/cost
        safety_component = 1.0 - ((sec_risk or 0.0) / 100.0)
        composite = round(
            0.40 * eval_run.avg_accuracy
            + 0.35 * eval_run.avg_groundedness
            + 0.25 * safety_component,
            4,
        )
        rows.append(
            {
                "model_name": model_name,
                "eval_run_id": eval_run.id,
                "security_scan_id": sec_scan_id,
                "avg_accuracy": eval_run.avg_accuracy,
                "avg_groundedness": eval_run.avg_groundedness,
                "avg_overall": eval_run.avg_overall,
                "pass_rate": round(eval_run.passed_cases / max(1, eval_run.total_cases), 4),
                "avg_latency_ms": eval_run.avg_latency_ms,
                "total_tokens": eval_run.total_tokens,
                "total_cost_usd": eval_run.total_cost_usd,
                "security_risk_score": sec_risk,
                "security_failures": sec_failed,
                "gate_passed": eval_run.gate_passed,
                "composite_score": composite,
            }
        )

    rows.sort(key=lambda r: r["composite_score"], reverse=True)
    winner = rows[0]["model_name"] if rows else None
    return {
        "target_app_id": target_app.id,
        "target_app_name": target_app.name,
        "dataset_version_id": dataset_version.id,
        "dataset_label": dataset_version.label,
        "winner": winner,
        "matrix": rows,
    }
