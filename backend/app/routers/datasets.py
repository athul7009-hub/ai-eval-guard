from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, selectinload

from app.auth import Actor, record_audit_log, require_permission
from app.database import get_db
from app.models import Dataset, DatasetVersion, TestCase
from app.schemas import (
    DatasetCreate,
    DatasetOut,
    DatasetVersionCreate,
    DatasetVersionOut,
    GenerateTestsRequest,
    TestCaseCreate,
    TestCaseOut,
)
from app.workflows.test_generator import generate_test_cases

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets & versioning"])


def _recompute_checksum(db: Session, version: DatasetVersion) -> None:
    cases = db.query(TestCase).filter(TestCase.dataset_version_id == version.id).all()
    payload = "|".join(sorted(f"{c.name}:{c.prompt}:{c.expected_answer}" for c in cases))
    version.checksum = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


@router.get("", response_model=list[DatasetOut])
def list_datasets(
    _: Actor = Depends(require_permission("read:datasets")),
    db: Session = Depends(get_db),
):
    return (
        db.query(Dataset)
        .options(selectinload(Dataset.versions).selectinload(DatasetVersion.test_cases))
        .order_by(Dataset.created_at.asc())
        .all()
    )


@router.post("", response_model=DatasetOut, status_code=201)
def create_dataset(
    payload: DatasetCreate,
    actor: Actor = Depends(require_permission("write:datasets")),
    db: Session = Depends(get_db),
):
    if db.query(Dataset).filter(Dataset.name == payload.name).first():
        raise HTTPException(status_code=409, detail="Dataset with this name already exists.")
    ds = Dataset(**payload.model_dump())
    db.add(ds)
    db.flush()
    v1 = DatasetVersion(dataset_id=ds.id, version_number=1, label="v1", checksum="empty", change_note="Initial version")
    db.add(v1)
    db.commit()
    db.refresh(ds)
    record_audit_log(db, actor, "create_dataset", "dataset", ds.id, details={"name": ds.name})
    return (
        db.query(Dataset)
        .options(selectinload(Dataset.versions).selectinload(DatasetVersion.test_cases))
        .filter(Dataset.id == ds.id)
        .first()
    )


@router.post("/{dataset_id}/versions", response_model=DatasetVersionOut, status_code=201)
def create_dataset_version(
    dataset_id: str,
    payload: DatasetVersionCreate,
    actor: Actor = Depends(require_permission("write:datasets")),
    db: Session = Depends(get_db),
):
    ds = db.get(Dataset, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    latest = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.version_number.desc())
        .first()
    )
    next_num = (latest.version_number + 1) if latest else 1
    version = DatasetVersion(
        dataset_id=dataset_id,
        version_number=next_num,
        label=payload.label or f"v{next_num}",
        change_note=payload.change_note or f"Snapshot version v{next_num}",
    )
    db.add(version)
    db.flush()

    if payload.clone_from_version_id:
        source_cases = db.query(TestCase).filter(TestCase.dataset_version_id == payload.clone_from_version_id).all()
        for sc in source_cases:
            db.add(
                TestCase(
                    dataset_version_id=version.id,
                    name=sc.name,
                    category=sc.category,
                    prompt=sc.prompt,
                    expected_answer=sc.expected_answer,
                    required_keywords=list(sc.required_keywords),
                    reference_context=list(sc.reference_context),
                    tags=list(sc.tags),
                    difficulty=sc.difficulty,
                    is_generated=sc.is_generated,
                )
            )
        db.flush()

    _recompute_checksum(db, version)
    db.commit()
    db.refresh(version)
    record_audit_log(db, actor, "create_dataset_version", "dataset_version", version.id, details={"label": version.label})
    return (
        db.query(DatasetVersion)
        .options(selectinload(DatasetVersion.test_cases))
        .filter(DatasetVersion.id == version.id)
        .first()
    )


@router.post("/versions/{version_id}/cases", response_model=TestCaseOut, status_code=201)
def add_test_case(
    version_id: str,
    payload: TestCaseCreate,
    actor: Actor = Depends(require_permission("write:datasets")),
    db: Session = Depends(get_db),
):
    version = db.get(DatasetVersion, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found.")
    tc = TestCase(dataset_version_id=version_id, **payload.model_dump())
    db.add(tc)
    db.flush()
    _recompute_checksum(db, version)
    db.commit()
    db.refresh(tc)
    record_audit_log(db, actor, "add_test_case", "test_case", tc.id, details={"version_id": version_id})
    return tc


@router.post("/versions/{version_id}/generate", response_model=list[TestCaseOut], status_code=201)
def auto_generate_cases(
    version_id: str,
    payload: GenerateTestsRequest,
    actor: Actor = Depends(require_permission("write:datasets")),
    db: Session = Depends(get_db),
):
    version = db.get(DatasetVersion, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found.")
    generated = generate_test_cases(topic=payload.topic, count=payload.count, include_adversarial=payload.include_adversarial)
    created: list[TestCase] = []
    for item in generated:
        tc = TestCase(dataset_version_id=version_id, **item)
        db.add(tc)
        created.append(tc)
    db.flush()
    _recompute_checksum(db, version)
    db.commit()
    for tc in created:
        db.refresh(tc)
    record_audit_log(db, actor, "auto_generate_tests", "dataset_version", version_id, details={"count": len(created)})
    return created
