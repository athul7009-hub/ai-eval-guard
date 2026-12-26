from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from app.auth import Actor, record_audit_log, require_permission
from app.database import get_db
from app.models import DatasetVersion, TargetApp, WorkflowRun
from app.schemas import ModelCompareRequest, WorkflowRunCreate, WorkflowRunOut
from app.workflows.compare import compare_models
from app.workflows.graph import run_langgraph_eval_workflow

router = APIRouter(prefix="/api/v1/workflows", tags=["workflows & comparison"])


@router.get("", response_model=list[WorkflowRunOut])
def list_workflow_runs(
    limit: int = Query(default=30, ge=1, le=100),
    _: Actor = Depends(require_permission("read:workflows")),
    db: Session = Depends(get_db),
):
    return db.query(WorkflowRun).order_by(WorkflowRun.created_at.desc()).limit(limit).all()


@router.post("/run", response_model=WorkflowRunOut, status_code=201)
def run_workflow(
    payload: WorkflowRunCreate,
    actor: Actor = Depends(require_permission("run:workflows")),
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

    wf = run_langgraph_eval_workflow(
        db=db,
        target_app=target_app,
        dataset_version=version,
        models_to_compare=payload.models_to_compare,
        auto_generate_count=payload.auto_generate_count,
        run_security=payload.run_security_scan,
        name=payload.name,
    )
    record_audit_log(
        db,
        actor,
        "run_workflow",
        "workflow_run",
        wf.id,
        details={"engine": wf.engine, "models": payload.models_to_compare},
    )
    return wf


@router.post("/compare")
def compare(
    payload: ModelCompareRequest,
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

    result = compare_models(db=db, target_app=target_app, dataset_version=version, models=payload.models)
    record_audit_log(db, actor, "compare_models", "target_app", target_app.id, details={"models": payload.models})
    return result
