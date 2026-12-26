from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import (
    Actor,
    generate_api_key,
    get_current_actor,
    permissions_for_role,
    record_audit_log,
    require_permission,
)
from app.config import get_settings
from app.database import get_db
from app.models import ApiKey, AuditLog, EvalRun, SecurityScan, WorkflowRun
from app.schemas import ApiKeyCreate, ApiKeyCreatedOut, ApiKeyOut, AuditLogOut, WhoAmIOut

router = APIRouter(prefix="/api/v1/auth", tags=["auth & audit"])


@router.get("/whoami", response_model=WhoAmIOut)
def whoami(actor: Actor = Depends(get_current_actor)):
    settings = get_settings()
    return WhoAmIOut(
        name=actor.name,
        role=actor.role,
        auth_required=settings.auth_required,
        permissions=permissions_for_role(actor.role),
    )


@router.get("/api-keys", response_model=list[ApiKeyOut])
def list_api_keys(
    _: Actor = Depends(require_permission("admin:api_keys")),
    db: Session = Depends(get_db),
):
    return db.query(ApiKey).order_by(ApiKey.created_at.desc()).all()


@router.post("/api-keys", response_model=ApiKeyCreatedOut, status_code=201)
def create_api_key(
    payload: ApiKeyCreate,
    actor: Actor = Depends(require_permission("admin:api_keys")),
    db: Session = Depends(get_db),
):
    raw_key, key_prefix, key_hash = generate_api_key()
    api_key = ApiKey(name=payload.name, key_prefix=key_prefix, key_hash=key_hash, role=payload.role, is_active=True)
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    record_audit_log(
        db=db,
        actor=actor,
        action="create_api_key",
        resource_type="api_key",
        resource_id=api_key.id,
        details={"name": payload.name, "role": payload.role},
    )
    return ApiKeyCreatedOut(
        id=api_key.id,
        name=api_key.name,
        key_prefix=api_key.key_prefix,
        role=api_key.role,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        last_used_at=api_key.last_used_at,
        raw_key=raw_key,
    )


@router.delete("/api-keys/{key_id}", status_code=204)
def revoke_api_key(
    key_id: str,
    actor: Actor = Depends(require_permission("admin:api_keys")),
    db: Session = Depends(get_db),
):
    key = db.get(ApiKey, key_id)
    if not key:
        raise HTTPException(status_code=404, detail="API key not found.")
    key.is_active = False
    db.commit()
    record_audit_log(db=db, actor=actor, action="revoke_api_key", resource_type="api_key", resource_id=key_id)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: Actor = Depends(require_permission("admin:audit_logs")),
    db: Session = Depends(get_db),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()


@router.post("/retention/purge")
def purge_old_records(
    days: int | None = Query(default=None, ge=0, le=3650),
    actor: Actor = Depends(require_permission("admin:delete")),
    db: Session = Depends(get_db),
):
    """Deletes eval runs, security scans, and workflow runs older than `days` (admin only)."""
    settings = get_settings()
    retention_days = settings.retention_days if days is None else days
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    deleted_evals = db.query(EvalRun).filter(EvalRun.created_at < cutoff).delete(synchronize_session=False)
    deleted_scans = db.query(SecurityScan).filter(SecurityScan.created_at < cutoff).delete(synchronize_session=False)
    deleted_workflows = db.query(WorkflowRun).filter(WorkflowRun.created_at < cutoff).delete(synchronize_session=False)
    db.commit()

    summary = {
        "retention_days": retention_days,
        "cutoff": cutoff.isoformat(),
        "deleted_eval_runs": deleted_evals,
        "deleted_security_scans": deleted_scans,
        "deleted_workflow_runs": deleted_workflows,
    }
    record_audit_log(db, actor, "retention_purge", "platform", status_value="allowed", details=summary)
    return summary
