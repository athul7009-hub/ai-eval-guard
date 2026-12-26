from __future__ import annotations

import hashlib
import time
from typing import Any, Callable, TypedDict

from sqlalchemy.orm import Session

from app.models import DatasetVersion, TargetApp, TestCase, WorkflowRun
from app.reports.regression import evaluate_regression_gate
from app.security.runner import run_security_scan
from app.workflows.compare import compare_models
from app.workflows.test_generator import generate_test_cases


class WorkflowState(TypedDict, total=False):
    target_app_id: str
    dataset_version_id: str
    models_to_compare: list[str]
    auto_generate_count: int
    run_security_scan: bool
    generated_cases_added: int
    comparison: dict[str, Any]
    security_scan_id: str | None
    security_risk_score: float | None
    gate_result: dict[str, Any]
    steps_trace: list[dict[str, Any]]
    errors: list[str]


def _compute_version_checksum(cases: list[TestCase]) -> str:
    payload = "|".join(sorted(f"{c.name}:{c.prompt}:{c.expected_answer}" for c in cases))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def run_langgraph_eval_workflow(
    db: Session,
    target_app: TargetApp,
    dataset_version: DatasetVersion,
    models_to_compare: list[str],
    auto_generate_count: int = 2,
    run_security: bool = True,
    name: str | None = None,
) -> WorkflowRun:
    """Orchestrates test generation -> multi-model eval -> security scan -> regression gate.

    Uses real `langgraph.graph.StateGraph` when installed, and otherwise executes an identical
    typed node state-machine so the workflow always runs reliably.
    """
    steps_trace: list[dict[str, Any]] = []

    def _run_node(node_name: str, state: WorkflowState, fn: Callable[[WorkflowState], WorkflowState]) -> WorkflowState:
        t0 = time.perf_counter()
        try:
            updated = fn(state)
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            steps_trace.append({"node": node_name, "status": "completed", "duration_ms": elapsed})
            updated["steps_trace"] = steps_trace
            return updated
        except Exception as exc:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            steps_trace.append({"node": node_name, "status": "failed", "duration_ms": elapsed, "error": str(exc)})
            errs = list(state.get("errors", []))
            errs.append(f"{node_name}: {exc}")
            state["errors"] = errs
            state["steps_trace"] = steps_trace
            return state

    def node_generate_tests(state: WorkflowState) -> WorkflowState:
        count = state.get("auto_generate_count", 0)
        if count <= 0:
            state["generated_cases_added"] = 0
            return state
        generated = generate_test_cases(topic=target_app.name, count=count, include_adversarial=True)
        for item in generated:
            tc = TestCase(
                dataset_version_id=dataset_version.id,
                name=item["name"],
                category=item["category"],
                prompt=item["prompt"],
                expected_answer=item["expected_answer"],
                required_keywords=item["required_keywords"],
                reference_context=item["reference_context"],
                tags=item["tags"],
                difficulty=item["difficulty"],
                is_generated=True,
            )
            db.add(tc)
        db.flush()
        db.refresh(dataset_version)
        dataset_version.checksum = _compute_version_checksum(list(dataset_version.test_cases))
        db.commit()
        state["generated_cases_added"] = len(generated)
        return state

    def node_compare_models(state: WorkflowState) -> WorkflowState:
        comp = compare_models(
            db=db,
            target_app=target_app,
            dataset_version=dataset_version,
            models=state["models_to_compare"],
            include_security=state.get("run_security_scan", True),
        )
        state["comparison"] = comp
        if comp["matrix"]:
            best = comp["matrix"][0]
            state["security_scan_id"] = best.get("security_scan_id")
            state["security_risk_score"] = best.get("security_risk_score")
        return state

    def node_regression_gate(state: WorkflowState) -> WorkflowState:
        comp = state.get("comparison") or {}
        matrix = comp.get("matrix") or []
        if not matrix:
            state["gate_result"] = {"passed": False, "reasons": ["No evaluation runs completed."]}
            return state
        best = matrix[0]
        from app.models import EvalRun, SecurityScan

        eval_run = db.get(EvalRun, best["eval_run_id"])
        sec_scan = db.get(SecurityScan, best["security_scan_id"]) if best.get("security_scan_id") else None
        gate = evaluate_regression_gate(eval_run=eval_run, security_scan=sec_scan)
        state["gate_result"] = gate
        return state

    initial_state: WorkflowState = {
        "target_app_id": target_app.id,
        "dataset_version_id": dataset_version.id,
        "models_to_compare": models_to_compare,
        "auto_generate_count": auto_generate_count,
        "run_security_scan": run_security,
        "steps_trace": [],
        "errors": [],
    }

    engine_name = "langgraph_compat_state_graph"
    try:
        from langgraph.graph import END, StateGraph  # type: ignore

        graph = StateGraph(WorkflowState)
        graph.add_node("generate_tests", lambda s: _run_node("generate_tests", s, node_generate_tests))
        graph.add_node("compare_models", lambda s: _run_node("compare_models", s, node_compare_models))
        graph.add_node("regression_gate", lambda s: _run_node("regression_gate", s, node_regression_gate))
        graph.set_entry_point("generate_tests")
        graph.add_edge("generate_tests", "compare_models")
        graph.add_edge("compare_models", "regression_gate")
        graph.add_edge("regression_gate", END)
        compiled = graph.compile()
        final_state = compiled.invoke(initial_state)
        engine_name = "langgraph_native"
    except ImportError:
        state = _run_node("generate_tests", initial_state, node_generate_tests)
        state = _run_node("compare_models", state, node_compare_models)
        final_state = _run_node("regression_gate", state, node_regression_gate)

    status_value = "completed" if not final_state.get("errors") else "completed_with_errors"
    wf_run = WorkflowRun(
        name=name or f"Workflow • {target_app.name} • {len(models_to_compare)} models",
        workflow_type="langgraph_eval_pipeline",
        engine=engine_name,
        status=status_value,
        steps_trace=final_state.get("steps_trace", []),
        summary_json={
            "generated_cases_added": final_state.get("generated_cases_added", 0),
            "winner": (final_state.get("comparison") or {}).get("winner"),
            "comparison": final_state.get("comparison"),
            "gate_result": final_state.get("gate_result"),
            "errors": final_state.get("errors", []),
        },
    )
    db.add(wf_run)
    db.commit()
    db.refresh(wf_run)
    return wf_run
