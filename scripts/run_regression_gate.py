#!/usr/bin/env python3
"""CI/CD regression gate CLI. Exits non-zero if accuracy, groundedness, or security thresholds fail."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal, init_db
from app.evaluators.runner import run_evaluation_suite
from app.models import Dataset, DatasetVersion, TargetApp
from app.reports.regression import evaluate_regression_gate
from app.security.runner import run_security_scan
from app.seed import seed_database


def main() -> int:
    parser = argparse.ArgumentParser(description="AI EvalGuard CI/CD Regression Gate")
    parser.add_argument("--app", default="AcmeCloud Support Bot (Hardened)", help="Target app name")
    parser.add_argument("--model", default=None, help="Optional model override")
    parser.add_argument("--min-accuracy", type=float, default=0.75)
    parser.add_argument("--min-groundedness", type=float, default=0.75)
    parser.add_argument("--max-critical", type=int, default=0)
    parser.add_argument("--max-high", type=int, default=1)
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        seed_database(db, run_initial_evals=False)
        target_app = db.query(TargetApp).filter(TargetApp.name == args.app).first()
        if not target_app:
            print(f"ERROR: Target app '{args.app}' not found.", file=sys.stderr)
            return 2

        dataset = db.query(Dataset).first()
        version = (
            db.query(DatasetVersion)
            .filter(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version_number.desc())
            .first()
        )
        eval_run = run_evaluation_suite(db, target_app, version, model_override=args.model)
        sec_scan = run_security_scan(db, target_app, model_override=args.model)
        gate = evaluate_regression_gate(
            eval_run=eval_run,
            security_scan=sec_scan,
            min_accuracy=args.min_accuracy,
            min_groundedness=args.min_groundedness,
            max_critical_security=args.max_critical,
            max_high_security=args.max_high,
        )
        print(json.dumps(gate, indent=2))
        return int(gate["exit_code"])
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
