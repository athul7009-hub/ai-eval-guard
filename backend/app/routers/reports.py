from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session, selectinload

from app.auth import Actor, require_permission
from app.database import get_db
from app.models import EvalRun, SecurityScan, TargetApp, WorkflowRun
from app.reports.generator import build_report_json, render_report_markdown

router = APIRouter(prefix="/api/v1/reports", tags=["reports & trends"])


@router.get("/overview")
def overview_summary(
    _: Actor = Depends(require_permission("read:reports")),
    db: Session = Depends(get_db),
):
    runs = db.query(EvalRun).order_by(EvalRun.created_at.asc()).all()
    scans = db.query(SecurityScan).order_by(SecurityScan.created_at.asc()).all()
    apps_count = db.query(TargetApp).count()
    wf_count = db.query(WorkflowRun).count()

    latest_run = runs[-1] if runs else None
    latest_scan = scans[-1] if scans else None
    total_tokens = sum(r.total_tokens for r in runs)
    total_cost = round(sum(r.total_cost_usd for r in runs), 6)
    avg_acc = round(sum(r.avg_accuracy for r in runs) / len(runs), 4) if runs else 0.0
    avg_grd = round(sum(r.avg_groundedness for r in runs) / len(runs), 4) if runs else 0.0
    gate_pass_rate = round(sum(1 for r in runs if r.gate_passed) / len(runs), 4) if runs else 1.0

    trends = [
        {
            "id": r.id,
            "label": r.created_at.strftime("%m-%d %H:%M"),
            "name": r.name,
            "model": r.model_name,
            "accuracy": r.avg_accuracy,
            "groundedness": r.avg_groundedness,
            "overall": r.avg_overall,
            "latency_ms": r.avg_latency_ms,
            "cost_usd": r.total_cost_usd,
        }
        for r in runs[-12:]
    ]

    sec_trends = [
        {
            "id": s.id,
            "label": s.created_at.strftime("%m-%d %H:%M"),
            "name": s.name,
            "risk_score": s.risk_score,
            "critical": s.critical_count,
            "high": s.high_count,
            "failed": s.failed_probes,
        }
        for s in scans[-10:]
    ]

    return {
        "counts": {
            "target_apps": apps_count,
            "eval_runs": len(runs),
            "security_scans": len(scans),
            "workflow_runs": wf_count,
        },
        "kpis": {
            "avg_accuracy": avg_acc,
            "avg_groundedness": avg_grd,
            "gate_pass_rate": gate_pass_rate,
            "latest_risk_score": latest_scan.risk_score if latest_scan else 0.0,
            "total_tokens": total_tokens,
            "total_cost_usd": total_cost,
            "latest_gate_passed": latest_run.gate_passed if latest_run else True,
        },
        "eval_trends": trends,
        "security_trends": sec_trends,
    }


@router.get("/export")
def export_report(
    eval_run_id: Optional[str] = Query(default=None),
    security_scan_id: Optional[str] = Query(default=None),
    fmt: str = Query(default="json", pattern="^(json|markdown)$"),
    _: Actor = Depends(require_permission("read:reports")),
    db: Session = Depends(get_db),
):
    eval_run = None
    sec_scan = None
    if eval_run_id:
        eval_run = db.query(EvalRun).options(selectinload(EvalRun.results)).filter(EvalRun.id == eval_run_id).first()
        if not eval_run:
            raise HTTPException(status_code=404, detail="Evaluation run not found.")
    else:
        eval_run = db.query(EvalRun).options(selectinload(EvalRun.results)).order_by(EvalRun.created_at.desc()).first()

    if security_scan_id:
        sec_scan = (
            db.query(SecurityScan)
            .options(selectinload(SecurityScan.findings))
            .filter(SecurityScan.id == security_scan_id)
            .first()
        )
        if not sec_scan:
            raise HTTPException(status_code=404, detail="Security scan not found.")
    else:
        sec_scan = (
            db.query(SecurityScan)
            .options(selectinload(SecurityScan.findings))
            .order_by(SecurityScan.created_at.desc())
            .first()
        )

    report = build_report_json(db, eval_run=eval_run, security_scan=sec_scan)
    if fmt == "markdown":
        return PlainTextResponse(content=render_report_markdown(report), media_type="text/markdown; charset=utf-8")
    return report
