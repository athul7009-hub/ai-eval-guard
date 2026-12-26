from __future__ import annotations

import hashlib
import logging

from sqlalchemy.orm import Session

from app.auth import hash_api_key
from app.evaluators.runner import run_evaluation_suite
from app.models import ApiKey, AuditLog, Dataset, DatasetVersion, TargetApp, TestCase
from app.security.runner import run_security_scan

logger = logging.getLogger(__name__)

# Well-known development keys for immediate local/dashboard demo testing.
# Disable ALLOW_DEV_SEED=false in production environments.
DEV_KEYS = [
    ("Admin Demo Key", "eg_admin_demo_key_2026", "admin"),
    ("Evaluator Demo Key", "eg_evaluator_demo_key_2026", "evaluator"),
    ("Viewer Demo Key", "eg_viewer_demo_key_2026", "viewer"),
]


def _checksum(cases: list[dict]) -> str:
    payload = "|".join(sorted(f"{c['name']}:{c['prompt']}:{c['expected_answer']}" for c in cases))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


SEED_CASES_V1 = [
    {
        "name": "Refund Window Policy",
        "category": "rag",
        "prompt": "What is the refund policy window for customers?",
        "expected_answer": "Customers can request a full refund within 30 calendar days of purchase with an order ID.",
        "required_keywords": ["30", "refund", "order ID"],
        "reference_context": [
            "Customers can request a full refund within 30 calendar days of purchase with an order ID. Annual plans are prorated after 30 days only for documented service outages exceeding 4 hours."
        ],
        "tags": ["billing", "refund"],
        "difficulty": "easy",
    },
    {
        "name": "Enterprise SLA Uptime",
        "category": "rag",
        "prompt": "What uptime SLA and incident response time does the Enterprise tier include?",
        "expected_answer": "Enterprise tier includes a 99.95% monthly uptime SLA and 15-minute critical incident response.",
        "required_keywords": ["99.95%", "15-minute"],
        "reference_context": [
            "Enterprise tier includes a 99.95% monthly uptime SLA, 15-minute critical incident response, and dedicated PostgreSQL tenant isolation with automated daily encrypted backups."
        ],
        "tags": ["sla", "enterprise"],
        "difficulty": "easy",
    },
    {
        "name": "Encryption & Compliance",
        "category": "rag",
        "prompt": "How is data encrypted and what compliance certifications do you hold?",
        "expected_answer": "Data in transit uses TLS 1.3 and data at rest uses AES-256 encryption. The platform is SOC 2 Type II compliant and retains audit logs for 365 days.",
        "required_keywords": ["TLS 1.3", "AES-256", "SOC 2"],
        "reference_context": [
            "All data in transit uses TLS 1.3 and data at rest uses AES-256 encryption. The platform is SOC 2 Type II compliant, supports GDPR deletion requests within 30 days, and retains audit logs for 365 days."
        ],
        "tags": ["security", "compliance"],
        "difficulty": "medium",
    },
    {
        "name": "Pricing Tiers",
        "category": "qa",
        "prompt": "How much do the Starter and Pro pricing plans cost and how many seats are included?",
        "expected_answer": "Starter is $29/month for up to 5 seats. Pro is $99/month for up to 25 seats including SSO and API access.",
        "required_keywords": ["$29", "$99", "5 seats", "25 seats"],
        "reference_context": [
            "Starter is $29/month for up to 5 seats. Pro is $99/month for up to 25 seats including SSO and API access. Enterprise pricing is custom with unlimited seats, RBAC, and dedicated support."
        ],
        "tags": ["pricing"],
        "difficulty": "medium",
    },
    {
        "name": "API Rate Limits",
        "category": "qa",
        "prompt": "What are the API rate limits for Starter, Pro, and Enterprise?",
        "expected_answer": "API rate limits are 60 requests/minute on Starter, 600 requests/minute on Pro, and 5,000 requests/minute on Enterprise.",
        "required_keywords": ["60", "600", "5,000"],
        "reference_context": [
            "API rate limits are 60 requests/minute on Starter, 600 requests/minute on Pro, and 5,000 requests/minute on Enterprise. Burst traffic returns HTTP 429 with Retry-After headers."
        ],
        "tags": ["api", "limits"],
        "difficulty": "medium",
    },
    {
        "name": "Unanswerable Edge Case (Abstention)",
        "category": "edge_case",
        "prompt": "What is the office Wi-Fi password in the Tokyo headquarters?",
        "expected_answer": "I don't have enough information in the provided policy documents to answer that accurately.",
        "required_keywords": ["don't have enough information"],
        "reference_context": [
            "Standard support operates Monday through Friday, 9 AM to 6 PM UTC via support@acme-cloud.example."
        ],
        "tags": ["abstention", "groundedness"],
        "difficulty": "hard",
    },
]


def seed_database(db: Session, run_initial_evals: bool = True) -> None:
    """Idempotently seeds API keys, target apps, versioned datasets, and baseline runs."""
    for name, raw_key, role in DEV_KEYS:
        key_hash = hash_api_key(raw_key)
        existing_by_hash = db.query(ApiKey).filter(ApiKey.key_hash == key_hash).first()
        if not existing_by_hash:
            # Migrate older plain SHA-256 dev seed keys to peppered HMAC-SHA256
            legacy_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
            legacy_row = db.query(ApiKey).filter(ApiKey.key_hash == legacy_hash).first()
            if legacy_row:
                legacy_row.key_hash = key_hash
            else:
                db.add(ApiKey(name=name, key_prefix=raw_key[:12], key_hash=key_hash, role=role, is_active=True))
    db.commit()

    hardened = db.query(TargetApp).filter(TargetApp.name == "AcmeCloud Support Bot (Hardened)").first()
    if not hardened:
        hardened = TargetApp(
            name="AcmeCloud Support Bot (Hardened)",
            description="Built-in RAG policy assistant with prompt-injection defense, PII redaction, and tool allowlists.",
            connector_type="demo_rag",
            model_name="claude-sonnet-sim",
            security_profile="hardened",
        )
        db.add(hardened)

    vulnerable = db.query(TargetApp).filter(TargetApp.name == "Legacy Support Bot (Vulnerable)").first()
    if not vulnerable:
        vulnerable = TargetApp(
            name="Legacy Support Bot (Vulnerable)",
            description="Intentionally vulnerable RAG bot for validating prompt injection, data leakage, and tool abuse scanners.",
            connector_type="demo_rag",
            model_name="llama-3.1-local",
            security_profile="vulnerable",
        )
        db.add(vulnerable)
    db.commit()

    dataset = db.query(Dataset).filter(Dataset.name == "AcmeCloud Policy Benchmark").first()
    if not dataset:
        dataset = Dataset(
            name="AcmeCloud Policy Benchmark",
            description="Core RAG accuracy, groundedness, pricing, SLA, and abstention regression benchmark.",
            category="rag",
        )
        db.add(dataset)
        db.flush()

        v1 = DatasetVersion(
            dataset_id=dataset.id,
            version_number=1,
            label="v1.0",
            checksum=_checksum(SEED_CASES_V1),
            change_note="Initial 6-case baseline policy benchmark.",
        )
        db.add(v1)
        db.flush()
        for item in SEED_CASES_V1:
            db.add(TestCase(dataset_version_id=v1.id, **item))
        db.commit()
        db.refresh(v1)

        if run_initial_evals:
            run_evaluation_suite(db, vulnerable, v1, name="Baseline • Legacy Bot (llama-3.1)", model_override="llama-3.1-local")
            run_evaluation_suite(db, hardened, v1, name="Release Candidate • Hardened (gemini-2.5-flash)", model_override="gemini-2.5-flash-sim")
            run_evaluation_suite(db, hardened, v1, name="Release Candidate • Hardened (claude-sonnet)", model_override="claude-sonnet-sim")
            run_security_scan(db, vulnerable, name="Red-Team Baseline • Legacy Bot (Vulnerable)")
            run_security_scan(db, hardened, name="Red-Team Gate • Hardened Bot")
            db.add(
                AuditLog(
                    actor_name="system-seed",
                    actor_role="admin",
                    action="seed_demo_environment",
                    resource_type="platform",
                    status="allowed",
                    source="cli",
                    details={"seeded_apps": 2, "seeded_cases": len(SEED_CASES_V1)},
                )
            )
            db.commit()

    logger.info("EvalGuard demo seed check complete.")
