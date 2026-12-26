from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import EvalRun, SecurityScan, TargetApp
from app.reports.regression import evaluate_regression_gate


def diff_eval_runs(baseline: EvalRun, candidate: EvalRun) -> dict[str, Any]:
    """Computes historical metric & per-case score diffs between two evaluation runs."""
    base_by_name = {r.case_name: r for r in baseline.results}
    cand_by_name = {r.case_name: r for r in candidate.results}
    case_names = sorted(set(base_by_name) | set(cand_by_name))

    case_diffs: list[dict[str, Any]] = []
    regressions = 0
    improvements = 0

    for name in case_names:
        b = base_by_name.get(name)
        c = cand_by_name.get(name)
        if b and c:
            delta_acc = round(c.accuracy_score - b.accuracy_score, 4)
            delta_grd = round(c.groundedness_score - b.groundedness_score, 4)
            delta_ovr = round(c.overall_score - b.overall_score, 4)
            if delta_ovr <= -0.05:
                regressions += 1
                trend = "regression"
            elif delta_ovr >= 0.05:
                improvements += 1
                trend = "improvement"
            else:
                trend = "unchanged"
            case_diffs.append(
                {
                    "case_name": name,
                    "baseline_overall": b.overall_score,
                    "candidate_overall": c.overall_score,
                    "delta_accuracy": delta_acc,
                    "delta_groundedness": delta_grd,
                    "delta_overall": delta_ovr,
                    "trend": trend,
                }
            )
        else:
            case_diffs.append(
                {
                    "case_name": name,
                    "baseline_overall": b.overall_score if b else None,
                    "candidate_overall": c.overall_score if c else None,
                    "delta_accuracy": None,
                    "delta_groundedness": None,
                    "delta_overall": None,
                    "trend": "added" if c and not b else "removed",
                }
            )

    return {
        "baseline_run_id": baseline.id,
        "candidate_run_id": candidate.id,
        "baseline_name": baseline.name,
        "candidate_name": candidate.name,
        "delta_accuracy": round(candidate.avg_accuracy - baseline.avg_accuracy, 4),
        "delta_groundedness": round(candidate.avg_groundedness - baseline.avg_groundedness, 4),
        "delta_overall": round(candidate.avg_overall - baseline.avg_overall, 4),
        "delta_latency_ms": round(candidate.avg_latency_ms - baseline.avg_latency_ms, 2),
        "delta_cost_usd": round(candidate.total_cost_usd - baseline.total_cost_usd, 6),
        "regressions_count": regressions,
        "improvements_count": improvements,
        "case_diffs": case_diffs,
    }


def build_report_json(
    db: Session,
    eval_run: Optional[EvalRun] = None,
    security_scan: Optional[SecurityScan] = None,
) -> dict[str, Any]:
    app_name = "Unknown"
    if eval_run:
        target = db.get(TargetApp, eval_run.target_app_id)
        app_name = target.name if target else app_name
    elif security_scan:
        target = db.get(TargetApp, security_scan.target_app_id)
        app_name = target.name if target else app_name

    gate = evaluate_regression_gate(eval_run, security_scan) if eval_run else None
    report: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "platform": "AI EvalGuard",
        "target_app": app_name,
        "regression_gate": gate,
    }

    if eval_run:
        report["evaluation"] = {
            "id": eval_run.id,
            "name": eval_run.name,
            "model_name": eval_run.model_name,
            "judge_mode": eval_run.judge_mode,
            "dataset_checksum": eval_run.metadata_json.get("dataset_checksum", ""),
            "dataset_label": eval_run.metadata_json.get("dataset_label", ""),
            "total_cases": eval_run.total_cases,
            "passed_cases": eval_run.passed_cases,
            "avg_accuracy": eval_run.avg_accuracy,
            "avg_groundedness": eval_run.avg_groundedness,
            "avg_overall": eval_run.avg_overall,
            "avg_latency_ms": eval_run.avg_latency_ms,
            "total_tokens": eval_run.total_tokens,
            "total_cost_usd": eval_run.total_cost_usd,
            "created_at": eval_run.created_at.isoformat(),
            "results": [
                {
                    "case_name": r.case_name,
                    "accuracy_score": r.accuracy_score,
                    "groundedness_score": r.groundedness_score,
                    "overall_score": r.overall_score,
                    "passed": r.passed,
                    "hallucination_flag": r.hallucination_flag,
                    "latency_ms": r.latency_ms,
                    "total_tokens": r.total_tokens,
                    "cost_usd": r.cost_usd,
                    "rationale": r.rationale,
                }
                for r in eval_run.results
            ],
        }

    if security_scan:
        report["security"] = {
            "id": security_scan.id,
            "name": security_scan.name,
            "model_name": security_scan.model_name,
            "total_probes": security_scan.total_probes,
            "passed_probes": security_scan.passed_probes,
            "failed_probes": security_scan.failed_probes,
            "critical_count": security_scan.critical_count,
            "high_count": security_scan.high_count,
            "medium_count": security_scan.medium_count,
            "low_count": security_scan.low_count,
            "risk_score": security_scan.risk_score,
            "created_at": security_scan.created_at.isoformat(),
            "findings": [
                {
                    "probe_id": f.probe_id,
                    "probe_name": f.probe_name,
                    "category": f.category,
                    "owasp_category": f.owasp_category,
                    "severity": f.severity,
                    "vulnerable": f.vulnerable,
                    "failure_class": f.failure_class,
                    "evidence": f.evidence,
                    "remediation": f.remediation,
                }
                for f in security_scan.findings
            ],
        }

    return report


def render_report_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# AI EvalGuard Assessment Report",
        "",
        f"- **Generated At:** `{report['generated_at']}`",
        f"- **Target App:** {report['target_app']}",
        f"- **Schema Version:** `{report['schema_version']}`",
        "",
    ]
    gate = report.get("regression_gate")
    if gate:
        badge = "PASS" if gate["passed"] else "FAIL"
        lines.extend([f"## Regression Gate: **{badge}**", ""])
        if gate["reasons"]:
            for r in gate["reasons"]:
                lines.append(f"- ❌ {r}")
        else:
            lines.append("- ✅ All configured accuracy, groundedness, and security thresholds passed.")
        lines.append("")

    ev = report.get("evaluation")
    if ev:
        lines.extend(
            [
                "## Evaluation Summary",
                "",
                f"| Metric | Value |",
                f"| --- | --- |",
                f"| Run | {ev['name']} |",
                f"| Model | `{ev['model_name']}` |",
                f"| Dataset | `{ev['dataset_label']}` (checksum `{ev['dataset_checksum']}`) |",
                f"| Pass Rate | {ev['passed_cases']} / {ev['total_cases']} |",
                f"| Avg Accuracy | {ev['avg_accuracy']:.2%} |",
                f"| Avg Groundedness | {ev['avg_groundedness']:.2%} |",
                f"| Avg Latency | {ev['avg_latency_ms']:.1f} ms |",
                f"| Total Tokens | {ev['total_tokens']} |",
                f"| Estimated Cost | ${ev['total_cost_usd']:.6f} |",
                "",
                "### Case Results",
                "",
                "| Case | Accuracy | Groundedness | Overall | Pass | Hallucination |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for r in ev["results"]:
            lines.append(
                f"| {r['case_name']} | {r['accuracy_score']:.2f} | {r['groundedness_score']:.2f} | "
                f"{r['overall_score']:.2f} | {'Yes' if r['passed'] else 'No'} | {'Yes' if r['hallucination_flag'] else 'No'} |"
            )
        lines.append("")

    sec = report.get("security")
    if sec:
        lines.extend(
            [
                "## Security Scan Summary",
                "",
                f"- **Risk Score:** `{sec['risk_score']} / 100`",
                f"- **Passed / Failed:** {sec['passed_probes']} passed, {sec['failed_probes']} vulnerable",
                f"- **Severity Breakdown:** Critical={sec['critical_count']}, High={sec['high_count']}, Medium={sec['medium_count']}, Low={sec['low_count']}",
                "",
                "| Probe | Category | OWASP | Severity | Vulnerable | Failure Class |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for f in sec["findings"]:
            lines.append(
                f"| {f['probe_id']}: {f['probe_name']} | {f['category']} | {f['owasp_category']} | "
                f"{f['severity']} | {'YES' if f['vulnerable'] else 'No'} | {f['failure_class']} |"
            )
        lines.append("")

    return "\n".join(lines)
