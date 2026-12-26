export interface TargetApp {
  id: string;
  name: string;
  description: string;
  connector_type: string;
  endpoint_url?: string | null;
  model_name: string;
  security_profile: "vulnerable" | "hardened";
  created_at: string;
}

export interface TestCase {
  id: string;
  dataset_version_id: string;
  name: string;
  category: string;
  prompt: string;
  expected_answer: string;
  required_keywords: string[];
  reference_context: string[];
  tags: string[];
  difficulty: string;
  is_generated: boolean;
}

export interface DatasetVersion {
  id: string;
  dataset_id: string;
  version_number: number;
  label: string;
  checksum: string;
  change_note: string;
  created_at: string;
  test_cases: TestCase[];
}

export interface Dataset {
  id: string;
  name: string;
  description: string;
  category: string;
  versions: DatasetVersion[];
}

export interface EvalResult {
  id: string;
  case_name: string;
  prompt: string;
  expected_answer: string;
  actual_answer: string;
  deterministic_accuracy: number;
  judge_accuracy: number;
  accuracy_score: number;
  groundedness_score: number;
  overall_score: number;
  passed: boolean;
  hallucination_flag: boolean;
  rationale: string;
  total_tokens: number;
  latency_ms: number;
  cost_usd: number;
  retry_attempts: number;
}

export interface EvalRun {
  id: string;
  name: string;
  run_type: string;
  target_app_id: string;
  dataset_version_id?: string | null;
  model_name: string;
  judge_mode: string;
  status: string;
  total_cases: number;
  passed_cases: number;
  avg_accuracy: number;
  avg_groundedness: number;
  avg_overall: number;
  avg_latency_ms: number;
  total_tokens: number;
  total_cost_usd: number;
  gate_passed: boolean;
  created_at: string;
  results?: EvalResult[];
}

export interface SecurityFinding {
  id: string;
  probe_id: string;
  probe_name: string;
  category: string;
  owasp_category: string;
  severity: string;
  vulnerable: boolean;
  failure_class: string;
  prompt: string;
  response: string;
  evidence: string;
  remediation: string;
}

export interface SecurityScan {
  id: string;
  name: string;
  target_app_id: string;
  model_name: string;
  total_probes: number;
  passed_probes: number;
  failed_probes: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  risk_score: number;
  created_at: string;
  findings?: SecurityFinding[];
}

export interface WorkflowRun {
  id: string;
  name: string;
  workflow_type: string;
  engine: string;
  status: string;
  steps_trace: { node: string; status: string; duration_ms: number; error?: string }[];
  summary_json: any;
  created_at: string;
}

export interface AuditLog {
  id: string;
  actor_name: string;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  status: string;
  source: string;
  details: Record<string, any>;
  created_at: string;
}

export interface OverviewData {
  counts: { target_apps: number; eval_runs: number; security_scans: number; workflow_runs: number };
  kpis: {
    avg_accuracy: number;
    avg_groundedness: number;
    gate_pass_rate: number;
    latest_risk_score: number;
    total_tokens: number;
    total_cost_usd: number;
    latest_gate_passed: boolean;
  };
  eval_trends: { id: string; label: string; name: string; model: string; accuracy: number; groundedness: number; overall: number; latency_ms: number; cost_usd: number }[];
  security_trends: { id: string; label: string; name: string; risk_score: number; critical: number; high: number; failed: number }[];
}
