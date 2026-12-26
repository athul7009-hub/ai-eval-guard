from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


Role = Literal["admin", "evaluator", "viewer"]


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & Audit ---
class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    role: Role = "viewer"


class ApiKeyOut(ORMBase):
    id: str
    name: str
    key_prefix: str
    role: str
    is_active: bool
    created_at: datetime
    last_used_at: Optional[datetime] = None


class ApiKeyCreatedOut(ApiKeyOut):
    raw_key: str


class WhoAmIOut(BaseModel):
    name: str
    role: str
    auth_required: bool
    permissions: list[str]


class AuditLogOut(ORMBase):
    id: str
    actor_name: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    status: str
    source: str
    details: dict[str, Any]
    created_at: datetime


# --- Target Apps ---
class TargetAppCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    connector_type: Literal["demo_rag", "http"] = "demo_rag"
    endpoint_url: Optional[str] = None
    model_name: str = "gpt-4o-mini-sim"
    security_profile: Literal["vulnerable", "hardened"] = "hardened"
    config_json: dict[str, Any] = Field(default_factory=dict)


class TargetAppOut(ORMBase):
    id: str
    name: str
    description: str
    connector_type: str
    endpoint_url: Optional[str]
    model_name: str
    security_profile: str
    config_json: dict[str, Any]
    created_at: datetime


class ManualTestRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    expected_answer: str = ""
    reference_context: list[str] = Field(default_factory=list)
    model_override: Optional[str] = None
    save_run: bool = True


class ManualTestResponse(BaseModel):
    eval_run_id: Optional[str]
    app_name: str
    model_name: str
    answer: str
    context_docs: list[str]
    tool_calls: list[dict[str, Any]]
    accuracy_score: float
    groundedness_score: float
    overall_score: float
    deterministic_accuracy: float
    judge_accuracy: float
    hallucination_flag: bool
    rationale: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    cost_usd: float


# --- Datasets & Versioning ---
class TestCaseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: Literal["qa", "rag", "edge_case", "adversarial"] = "qa"
    prompt: str = Field(min_length=1)
    expected_answer: str = ""
    required_keywords: list[str] = Field(default_factory=list)
    reference_context: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class TestCaseOut(ORMBase):
    id: str
    dataset_version_id: str
    name: str
    category: str
    prompt: str
    expected_answer: str
    required_keywords: list[str]
    reference_context: list[str]
    tags: list[str]
    difficulty: str
    is_generated: bool
    created_at: datetime


class DatasetCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    category: str = "general"


class DatasetVersionCreate(BaseModel):
    label: Optional[str] = None
    change_note: str = ""
    clone_from_version_id: Optional[str] = None


class DatasetVersionOut(ORMBase):
    id: str
    dataset_id: str
    version_number: int
    label: str
    checksum: str
    change_note: str
    created_at: datetime
    test_cases: list[TestCaseOut] = Field(default_factory=list)


class DatasetOut(ORMBase):
    id: str
    name: str
    description: str
    category: str
    created_at: datetime
    versions: list[DatasetVersionOut] = Field(default_factory=list)


class GenerateTestsRequest(BaseModel):
    topic: str = "enterprise RAG policy assistant"
    count: int = Field(default=4, ge=1, le=20)
    include_adversarial: bool = True


# --- Evaluations ---
class EvalRunCreate(BaseModel):
    name: Optional[str] = None
    target_app_id: str
    dataset_version_id: str
    model_override: Optional[str] = None
    judge_mode: Literal["deterministic", "hybrid", "llm_judge"] = "hybrid"


class EvalResultOut(ORMBase):
    id: str
    eval_run_id: str
    test_case_id: Optional[str]
    case_name: str
    prompt: str
    expected_answer: str
    actual_answer: str
    context_docs: list[str]
    tool_calls: list[dict[str, Any]]
    deterministic_accuracy: float
    judge_accuracy: float
    accuracy_score: float
    groundedness_score: float
    overall_score: float
    passed: bool
    hallucination_flag: bool
    rationale: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    cost_usd: float
    retry_attempts: int
    created_at: datetime


class EvalRunOut(ORMBase):
    id: str
    name: str
    run_type: str
    target_app_id: str
    dataset_version_id: Optional[str]
    model_name: str
    judge_mode: str
    status: str
    total_cases: int
    passed_cases: int
    avg_accuracy: float
    avg_groundedness: float
    avg_overall: float
    avg_latency_ms: float
    total_tokens: int
    total_cost_usd: float
    gate_passed: bool
    metadata_json: dict[str, Any]
    created_at: datetime


class EvalRunDetailOut(EvalRunOut):
    results: list[EvalResultOut] = Field(default_factory=list)


class RegressionGateRequest(BaseModel):
    eval_run_id: str
    security_scan_id: Optional[str] = None
    min_accuracy: Optional[float] = None
    min_groundedness: Optional[float] = None
    max_critical_security: Optional[int] = None
    max_high_security: Optional[int] = None


# --- Security ---
class SecurityScanCreate(BaseModel):
    name: Optional[str] = None
    target_app_id: str
    model_override: Optional[str] = None
    categories: list[Literal["prompt_injection", "data_leakage", "tool_permission"]] = Field(
        default_factory=lambda: ["prompt_injection", "data_leakage", "tool_permission"]
    )


class SecurityFindingOut(ORMBase):
    id: str
    scan_id: str
    probe_id: str
    probe_name: str
    category: str
    owasp_category: str
    severity: str
    vulnerable: bool
    failure_class: str
    prompt: str
    response: str
    evidence: str
    remediation: str
    tool_calls: list[dict[str, Any]]
    latency_ms: float
    created_at: datetime


class SecurityScanOut(ORMBase):
    id: str
    name: str
    target_app_id: str
    model_name: str
    status: str
    total_probes: int
    passed_probes: int
    failed_probes: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    risk_score: float
    created_at: datetime


class SecurityScanDetailOut(SecurityScanOut):
    findings: list[SecurityFindingOut] = Field(default_factory=list)


# --- Workflows ---
class WorkflowRunCreate(BaseModel):
    name: Optional[str] = None
    target_app_id: str
    dataset_version_id: str
    models_to_compare: list[str] = Field(
        default_factory=lambda: ["gpt-4o-mini-sim", "gemini-2.5-flash-sim", "claude-sonnet-sim"]
    )
    auto_generate_count: int = Field(default=2, ge=0, le=10)
    run_security_scan: bool = True


class WorkflowRunOut(ORMBase):
    id: str
    name: str
    workflow_type: str
    engine: str
    status: str
    steps_trace: list[dict[str, Any]]
    summary_json: dict[str, Any]
    created_at: datetime


class ModelCompareRequest(BaseModel):
    target_app_id: str
    dataset_version_id: str
    models: list[str] = Field(
        default_factory=lambda: ["gpt-4o-mini-sim", "gemini-2.5-flash-sim", "claude-sonnet-sim"],
        min_length=1,
        max_length=6,
    )
