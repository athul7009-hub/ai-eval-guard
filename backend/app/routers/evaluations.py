from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from app.auth import Actor, record_audit_log, require_permission
from app.database import get_db
from app.evaluators.runner import run_evaluation_suite
from app.models import DatasetVersion, EvalRun, SecurityScan, TargetApp
from app.reports.generator import diff_eval_runs
from app.reports.regression import evaluate_regression_gate
from app.schemas import EvalRunCreate, EvalRunDetailOut, EvalRunOut, RegressionGateRequest

router = APIRouter(prefix="/api/v1/evaluations", tags=["evaluations"])


@router.get("", response_model=list[EvalRunOut])
def list_eval_runs(
    limit: int = Query(default=50, ge=1, le=200),
    _: Actor = Depends(require_permission("read:evaluations")),
    db: Session = Depends(get_db),
):
    return db.query(EvalRun).order_by(EvalRun.created_at.desc()).limit(limit).all()


@router.get("/{run_id}", response_model=EvalRunDetailOut)
def get_eval_run(
    run_id: str,
    _: Actor = Depends(require_permission("read:evaluations")),
    db: Session = Depends(get_db),
):
    run = db.query(EvalRun).options(selectinload(EvalRun.results)).filter(EvalRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return run


@router.post("/run", response_model=EvalRunDetailOut, status_code=201)
def start_eval_run(
    payload: EvalRunCreate,
    actor: Actor = Depends(require_permission("run:evaluations")),
    db: Session = Depends(get_db),
):
    target_app = db.get(TargetApp, payload.target_app_id)
    if not target_app:
        raise HTTPException(status_code=404, detail="Target app not found.")
    version = (
        db.query(DatasetVersion)
        .options(selectinload(DatasetVersion.test_cases))
        .filter(DatasetVersion.id == payload.dataset_version_id)
        .first()
    )
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found.")

    eval_run = run_evaluation_suite(
        db=db,
        target_app=target_app,
        dataset_version=version,
        name=payload.name,
        model_override=payload.model_override,
        judge_mode=payload.judge_mode,
    )
    record_audit_log(
        db,
        actor,
        "run_evaluation",
        "eval_run",
        eval_run.id,
        details={"app": target_app.name, "model": eval_run.model_name, "dataset": version.label},
    )
    return db.query(EvalRun).options(selectinload(EvalRun.results)).filter(EvalRun.id == eval_run.id).first()


@router.get("/{baseline_id}/diff/{candidate_id}")
def diff_runs(
    baseline_id: str,
    candidate_id: str,
    _: Actor = Depends(require_permission("read:evaluations")),
    db: Session = Depends(get_db),
):
    baseline = db.query(EvalRun).options(selectinload(EvalRun.results)).filter(EvalRun.id == baseline_id).first()
    candidate = db.query(EvalRun).options(selectinload(EvalRun.results)).filter(EvalRun.id == candidate_id).first()
    if not baseline or not candidate:
        raise HTTPException(status_code=404, detail="One or both evaluation runs not found.")
    return diff_eval_runs(baseline, candidate)


@router.post("/regression-gate")
def check_regression_gate(
    payload: RegressionGateRequest,
    _: Actor = Depends(require_permission("read:evaluations")),
    db: Session = Depends(get_db),
):
    eval_run = db.get(EvalRun, payload.eval_run_id)
    if not eval_run:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    sec_scan = db.get(SecurityScan, payload.security_scan_id) if payload.security_scan_id else None
    return evaluate_regression_gate(
        eval_run=eval_run,
        security_scan=sec_scan,
        min_accuracy=payload.min_accuracy,
        min_groundedness=payload.min_groundedness,
        max_critical_security=payload.max_critical_security,
        max_high_security=payload.max_high_security,
    )
