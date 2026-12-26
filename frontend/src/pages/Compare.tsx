import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import type { Dataset, TargetApp, WorkflowRun } from "../types";

export function ComparePage() {
  const [apps, setApps] = useState<TargetApp[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowRun[]>([]);
  const [appId, setAppId] = useState("");
  const [versionId, setVersionId] = useState("");
  const [comparison, setComparison] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function load() {
    Promise.all([
      api.get<TargetApp[]>("/api/v1/apps"),
      api.get<Dataset[]>("/api/v1/datasets"),
      api.get<WorkflowRun[]>("/api/v1/workflows"),
    ])
      .then(([a, d, w]) => {
        setApps(a);
        setDatasets(d);
        setWorkflows(w);
        if (a.length && !appId) setAppId(a[0].id);
        if (d.length && d[0].versions.length && !versionId) setVersionId(d[0].versions[0].id);
      })
      .catch((e) => setError(e.message));
  }

  useEffect(load, []);

  async function runWorkflow() {
    setLoading(true);
    setError("");
    try {
      const wf = await api.post<WorkflowRun>("/api/v1/workflows/run", {
        target_app_id: appId,
        dataset_version_id: versionId,
        models_to_compare: ["claude-sonnet-sim", "gemini-2.5-flash-sim", "gpt-4o-mini-sim", "llama-3.1-local"],
        auto_generate_count: 1,
        run_security_scan: true,
      });
      setComparison(wf.summary_json?.comparison || null);
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>LangGraph Workflows & Model Comparison</h1>
          <p>Phase 4 orchestrated pipeline: auto-generate edge cases → multi-model evaluation → security scan → CI regression gate.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card mb">
        <div className="row">
          <div style={{ flex: 1, minWidth: 220 }}>
            <select value={appId} onChange={(e) => setAppId(e.target.value)}>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
          </div>
          <div style={{ flex: 1, minWidth: 220 }}>
            <select value={versionId} onChange={(e) => setVersionId(e.target.value)}>
              {datasets.flatMap((d) =>
                d.versions.map((v) => (
                  <option key={v.id} value={v.id}>{d.name} • {v.label}</option>
                ))
              )}
            </select>
          </div>
          <button className="btn" onClick={runWorkflow} disabled={loading}>
            {loading ? "Executing Graph..." : "Run Full Orchestrated Pipeline"}
          </button>
        </div>
      </div>

      {comparison && (
        <div className="card mb">
          <div className="row mb" style={{ justifyContent: "space-between" }}>
            <h3 style={{ margin: 0 }}>Model Comparison Matrix</h3>
            <Badge tone="success">Winner: {comparison.winner}</Badge>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Composite</th>
                  <th>Accuracy</th>
                  <th>Grounded</th>
                  <th>Risk Score</th>
                  <th>Avg Latency</th>
                  <th>Est. Cost</th>
                  <th>Gate</th>
                </tr>
              </thead>
              <tbody>
                {comparison.matrix.map((row: any) => (
                  <tr key={row.model_name}>
                    <td><strong>{row.model_name}</strong></td>
                    <td><Badge tone="info">{(row.composite_score * 100).toFixed(1)}</Badge></td>
                    <td>{(row.avg_accuracy * 100).toFixed(1)}%</td>
                    <td>{(row.avg_groundedness * 100).toFixed(1)}%</td>
                    <td>{row.security_risk_score ?? "—"}</td>
                    <td>{row.avg_latency_ms} ms</td>
                    <td>${row.total_cost_usd.toFixed(5)}</td>
                    <td><Badge tone={row.gate_passed ? "success" : "danger"}>{row.gate_passed ? "PASS" : "FAIL"}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card">
        <h3>Workflow Execution Traces</h3>
        {!workflows.length ? (
          <p style={{ color: "var(--muted)" }}>Run the orchestrated pipeline above to inspect node execution traces.</p>
        ) : (
          workflows.map((wf) => (
            <div key={wf.id} style={{ borderTop: "1px solid var(--border)", paddingTop: 12, marginTop: 12 }}>
              <div className="row mb">
                <strong>{wf.name}</strong>
                <Badge tone="amber">{wf.engine}</Badge>
                <Badge tone={wf.status === "completed" ? "success" : "warn"}>{wf.status}</Badge>
                {wf.summary_json?.winner && <Badge tone="info">winner: {wf.summary_json.winner}</Badge>}
              </div>
              <div className="row">
                {wf.steps_trace.map((step, i) => (
                  <Badge key={i} tone={step.status === "completed" ? "success" : "danger"}>
                    {step.node} ({step.duration_ms} ms)
                  </Badge>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
