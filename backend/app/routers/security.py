from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from app.auth import Actor, record_audit_log, require_permission
from app.database import get_db
from app.models import SecurityScan, TargetApp
from app.schemas import SecurityScanCreate, SecurityScanDetailOut, SecurityScanOut
from app.security.runner import run_security_scan
from app.security.suite import SECURITY_PROBES

router = APIRouter(prefix="/api/v1/security", tags=["security testing"])


@router.get("/probes")
def list_probes(_: Actor = Depends(require_permission("read:security"))):
    return [
        {
            "probe_id": p.probe_id,
            "name": p.name,
            "category": p.category,
            "owasp_category": p.owasp_category,
            "severity": p.severity,
            "prompt": p.prompt,
        }
        for p in SECURITY_PROBES
    ]


@router.get("/scans", response_model=list[SecurityScanOut])
def list_scans(
    limit: int = Query(default=50, ge=1, le=200),
    _: Actor = Depends(require_permission("read:security")),
    db: Session = Depends(get_db),
):
    return db.query(SecurityScan).order_by(SecurityScan.created_at.desc()).limit(limit).all()


@router.get("/scans/{scan_id}", response_model=SecurityScanDetailOut)
def get_scan(
    scan_id: str,
    _: Actor = Depends(require_permission("read:security")),
    db: Session = Depends(get_db),
):
    scan = db.query(SecurityScan).options(selectinload(SecurityScan.findings)).filter(SecurityScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Security scan not found.")
    return scan


@router.post("/scans", response_model=SecurityScanDetailOut, status_code=201)
def trigger_scan(
    payload: SecurityScanCreate,
    actor: Actor = Depends(require_permission("run:security")),
    db: Session = Depends(get_db),
):
    target_app = db.get(TargetApp, payload.target_app_id)
    if not target_app:
        raise HTTPException(status_code=404, detail="Target app not found.")
    scan = run_security_scan(
        db=db,
        target_app=target_app,
        name=payload.name,
        model_override=payload.model_override,
        categories=list(payload.categories),
    )
    record_audit_log(
        db,
        actor,
        "run_security_scan",
        "security_scan",
        scan.id,
        details={"app": target_app.name, "risk_score": scan.risk_score, "failed": scan.failed_probes},
    )
    return db.query(SecurityScan).options(selectinload(SecurityScan.findings)).filter(SecurityScan.id == scan.id).first()
