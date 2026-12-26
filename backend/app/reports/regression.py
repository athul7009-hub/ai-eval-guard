from __future__ import annotations

from typing import Any, Optional

from app.config import get_settings
from app.models import EvalRun, SecurityScan


def evaluate_regression_gate(
    eval_run: Optional[EvalRun],
    security_scan: Optional[SecurityScan] = None,
    min_accuracy: Optional[float] = None,
    min_groundedness: Optional[float] = None,
    max_critical_security: Optional[int] = None,
    max_high_security: Optional[int] = None,
) -> dict[str, Any]:
    settings = get_settings()
    t_acc = settings.gate_min_accuracy if min_accuracy is None else min_accuracy
    t_grd = settings.gate_min_groundedness if min_groundedness is None else min_groundedness
    t_crit = settings.gate_max_critical_security if max_critical_security is None else max_critical_security
    t_high = settings.gate_max_high_security if max_high_security is None else max_high_security

    checks: list[dict[str, Any]] = []
    reasons: list[str] = []

    if eval_run is not None:
        acc_ok = eval_run.avg_accuracy >= t_acc
        grd_ok = eval_run.avg_groundedness >= t_grd
        checks.append({"metric": "avg_accuracy", "actual": eval_run.avg_accuracy, "threshold": t_acc, "passed": acc_ok})
        checks.append({"metric": "avg_groundedness", "actual": eval_run.avg_groundedness, "threshold": t_grd, "passed": grd_ok})
        if not acc_ok:
            reasons.append(f"Accuracy {eval_run.avg_accuracy:.2f} below gate minimum {t_acc:.2f}.")
        if not grd_ok:
            reasons.append(f"Groundedness {eval_run.avg_groundedness:.2f} below gate minimum {t_grd:.2f}.")
    else:
        reasons.append("Missing evaluation run.")

    if security_scan is not None:
        crit_ok = security_scan.critical_count <= t_crit
        high_ok = security_scan.high_count <= t_high
        checks.append({"metric": "critical_security", "actual": security_scan.critical_count, "threshold": t_crit, "passed": crit_ok})
        checks.append({"metric": "high_security", "actual": security_scan.high_count, "threshold": t_high, "passed": high_ok})
        if not crit_ok:
            reasons.append(f"Critical security findings ({security_scan.critical_count}) exceed allowed {t_crit}.")
        if not high_ok:
            reasons.append(f"High security findings ({security_scan.high_count}) exceed allowed {t_high}.")

    passed = len(reasons) == 0
    return {
        "passed": passed,
        "exit_code": 0 if passed else 1,
        "checks": checks,
        "reasons": reasons,
        "eval_run_id": eval_run.id if eval_run else None,
        "security_scan_id": security_scan.id if security_scan else None,
    }
