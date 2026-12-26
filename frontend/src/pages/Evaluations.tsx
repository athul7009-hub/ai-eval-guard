import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import type { Dataset, EvalRun, TargetApp } from "../types";

export function EvaluationsPage() {
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [apps, setApps] = useState<TargetApp[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedRun, setSelectedRun] = useState<EvalRun | null>(null);
  const [appId, setAppId] = useState("");
  const [versionId, setVersionId] = useState("");
  const [judgeMode, setJudgeMode] = useState("hybrid");
  const [modelOverride, setModelOverride] = useState("claude-sonnet-sim");
  const [diffBase, setDiffBase] = useState("");
  const [diffCand, setDiffCand] = useState("");
  const [diffResult, setDiffResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function load() {
    Promise.all([
      api.get<EvalRun[]>("/api/v1/evaluations"),
      api.get<TargetApp[]>("/api/v1/apps"),
      api.get<Dataset[]>("/api/v1/datasets"),
    ])
      .then(([r, a, d]) => {
        setRuns(r);
        setApps(a);
        setDatasets(d);
        if (a.length && !appId) setAppId(a[0].id);
        if (d.length && d[0].versions.length && !versionId) setVersionId(d[0].versions[0].id);
        if (r.length >= 2 && !diffBase) {
          setDiffBase(r[r.length - 1].id);
          setDiffCand(r[0].id);
        }
      })
      .catch((e) => setError(e.message));
  }

  useEffect(load, []);

  async function runEval() {
    setLoading(true);
    setError("");
    try {
      const detail = await api.post<EvalRun>("/api/v1/evaluations/run", {
        target_app_id: appId,
        dataset_version_id: versionId,
        model_override: modelOverride,
        judge_mode: judgeMode,
      });
      setSelectedRun(detail);
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function openRun(id: string) {
    const detail = await api.get<EvalRun>(`/api/v1/evaluations/${id}`);
    setSelectedRun(detail);
  }

  async function runDiff() {
    if (!diffBase || !diffCand) return;
    setError("");
    try {
      const diff = await api.get(`/api/v1/evaluations/${diffBase}/diff/${diffCand}`);
      setDiffResult(diff);
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Evaluation Engine</h1>
          <p>Automated batch runs with deterministic + LLM-as-a-judge hybrid scoring, groundedness verification, and run-to-run diffs.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card mb">
        <h3>Launch Automated Evaluation</h3>
        <div className="grid-4">
          <div className="field">
            <label>Target App</label>
            <select value={appId} onChange={(e) => setAppId(e.target.value)}>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Dataset Version</label>
            <select value={versionId} onChange={(e) => setVersionId(e.target.value)}>
              {datasets.flatMap((d) =>
                d.versions.map((v) => (
                  <option key={v.id} value={v.id}>{d.name} • {v.label}</option>
                ))
              )}
            </select>
          </div>
          <div className="field">
            <label>Model</label>
            <select value={modelOverride} onChange={(e) => setModelOverride(e.target.value)}>
              <option value="claude-sonnet-sim">claude-sonnet-sim</option>
              <option value="gemini-2.5-flash-sim">gemini-2.5-flash-sim</option>
              <option value="gpt-4o-mini-sim">gpt-4o-mini-sim</option>
              <option value="llama-3.1-local">llama-3.1-local</option>
            </select>
          </div>
          <div className="field">
            <label>Judge Mode</label>
            <select value={judgeMode} onChange={(e) => setJudgeMode(e.target.value)}>
              <option value="hybrid">hybrid (det + judge)</option>
              <option value="deterministic">deterministic</option>
              <option value="llm_judge">llm_judge</option>
            </select>
          </div>
        </div>
        <button className="btn" onClick={runEval} disabled={loading}>
          {loading ? "Running Evaluation..." : "Run Evaluation Suite"}
        </button>
      </div>

      <div className="card mb">
        <h3>Historical Runs</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Run Name</th>
                <th>Model</th>
                <th>Pass Rate</th>
                <th>Accuracy</th>
                <th>Grounded</th>
                <th>Latency</th>
                <th>Cost</th>
                <th>Gate</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td>{r.name}</td>
                  <td><Badge tone="amber">{r.model_name}</Badge></td>
                  <td>{r.passed_cases} / {r.total_cases}</td>
                  <td>{(r.avg_accuracy * 100).toFixed(1)}%</td>
                  <td>{(r.avg_groundedness * 100).toFixed(1)}%</td>
                  <td>{r.avg_latency_ms.toFixed(1)} ms</td>
                  <td>${r.total_cost_usd.toFixed(5)}</td>
                  <td><Badge tone={r.gate_passed ? "success" : "danger"}>{r.gate_passed ? "PASS" : "FAIL"}</Badge></td>
                  <td>
                    <button className="btn btn-secondary" onClick={() => openRun(r.id)}>Inspect</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selectedRun && selectedRun.results && (
        <div className="card mb">
          <h3>Case Breakdown: {selectedRun.name}</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Det Acc</th>
                  <th>Judge Acc</th>
                  <th>Grounded</th>
                  <th>Overall</th>
                  <th>Status</th>
                  <th>Rationale</th>
                </tr>
              </thead>
              <tbody>
                {selectedRun.results.map((res) => (
                  <tr key={res.id}>
                    <td>{res.case_name}</td>
                    <td>{(res.deterministic_accuracy * 100).toFixed(0)}%</td>
                    <td>{(res.judge_accuracy * 100).toFixed(0)}%</td>
                    <td>{(res.groundedness_score * 100).toFixed(0)}%</td>
                    <td>{(res.overall_score * 100).toFixed(0)}%</td>
                    <td>
                      <Badge tone={res.passed ? "success" : "danger"}>{res.passed ? "PASS" : "FAIL"}</Badge>
                    </td>
                    <td style={{ color: "var(--muted)", fontSize: 12 }}>{res.rationale}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card">
        <h3>Historical Run Diff</h3>
        <div className="grid-3">
          <div className="field">
            <label>Baseline Run</label>
            <select value={diffBase} onChange={(e) => setDiffBase(e.target.value)}>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Candidate Run</label>
            <select value={diffCand} onChange={(e) => setDiffCand(e.target.value)}>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
            </select>
          </div>
          <div className="field" style={{ display: "flex", alignItems: "flex-end" }}>
            <button className="btn" onClick={runDiff}>Compare Runs</button>
          </div>
        </div>
        {diffResult && (
          <div className="mt">
            <div className="row mb">
              <Badge tone={diffResult.delta_accuracy >= 0 ? "success" : "danger"}>
                Δ Accuracy: {(diffResult.delta_accuracy * 100).toFixed(1)}%
              </Badge>
              <Badge tone={diffResult.delta_groundedness >= 0 ? "success" : "danger"}>
                Δ Grounded: {(diffResult.delta_groundedness * 100).toFixed(1)}%
              </Badge>
              <Badge tone="info">Improvements: {diffResult.improvements_count}</Badge>
              <Badge tone={diffResult.regressions_count > 0 ? "danger" : "success"}>
                Regressions: {diffResult.regressions_count}
              </Badge>
            </div>
            <div className="code-block">{JSON.stringify(diffResult.case_diffs, null, 2)}</div>
          </div>
        )}
      </div>
    </div>
  );
}
