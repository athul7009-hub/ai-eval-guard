import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import { MetricCard } from "../components/MetricCard";
import { TrendChart } from "../components/TrendChart";
import type { Dataset, OverviewData, SecurityScan, TargetApp } from "../types";

interface OverviewProps {
  refreshKey: number;
  onRunComplete?: () => void;
  quickRunToken?: number;
}

export function OverviewPage({ refreshKey, onRunComplete, quickRunToken }: OverviewProps) {
  const [data, setData] = useState<OverviewData | null>(null);
  const [scans, setScans] = useState<SecurityScan[]>([]);
  const [apps, setApps] = useState<TargetApp[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [running, setRunning] = useState(false);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");

  function load() {
    setError("");
    Promise.all([
      api.get<OverviewData>("/api/v1/reports/overview"),
      api.get<SecurityScan[]>("/api/v1/security/scans?limit=6"),
      api.get<TargetApp[]>("/api/v1/apps"),
      api.get<Dataset[]>("/api/v1/datasets"),
    ])
      .then(([ov, sc, ap, ds]) => {
        setData(ov);
        setScans(sc);
        setApps(ap);
        setDatasets(ds);
      })
      .catch((e) => setError(e.message));
  }

  useEffect(load, [refreshKey]);

  async function triggerQuickEval() {
    if (!apps.length || !datasets.length || !datasets[0].versions.length) return;
    const hardened = apps.find((a) => a.security_profile === "hardened") || apps[0];
    setRunning(true);
    setError("");
    setToast("");
    try {
      const res = await api.post<any>("/api/v1/evaluations/run", {
        target_app_id: hardened.id,
        dataset_version_id: datasets[0].versions[0].id,
        model_override: "claude-sonnet-sim",
        judge_mode: "hybrid",
      });
      setToast(`Completed "${res.name}" — Accuracy ${(res.avg_accuracy * 100).toFixed(1)}%, Grounded ${(res.avg_groundedness * 100).toFixed(1)}%.`);
      load();
      onRunComplete?.();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }

  useEffect(() => {
    if (quickRunToken && quickRunToken > 0) {
      triggerQuickEval();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quickRunToken]);

  if (error && !data) return <div className="alert alert-error">{error}</div>;
  if (!data) return <div className="card">Loading platform overview...</div>;

  const latestHardenedScan = scans.find((s) => s.name.toLowerCase().includes("hardened"));
  const latestVulnScan = scans.find((s) => s.failed_probes > 0);

  // Deduplicate latest run per model for a crisp comparison matrix
  const latestByModel = new Map<string, OverviewData["eval_trends"][number]>();
  for (const r of data.eval_trends) {
    latestByModel.set(r.model, r);
  }
  const modelRows = Array.from(latestByModel.values()).sort(
    (a, b) => b.overall - a.overall || a.latency_ms - b.latency_ms
  );
  const topModel = modelRows[0]?.model;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Platform Overview</h1>
          <p>Quality, groundedness, OWASP security risk, token spend, and CI/CD regression gate telemetry.</p>
        </div>
        <div className="row">
          <Badge tone={data.kpis.latest_gate_passed ? "success" : "danger"} dot>
            {data.kpis.latest_gate_passed ? "CI Gate: PASS" : "CI Gate: FAIL"}
          </Badge>
          <button className="btn" onClick={triggerQuickEval} disabled={running}>
            {running ? "Running Eval..." : "Run Eval Suite"}
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {toast && <div className="alert alert-success">{toast}</div>}

      <div className="grid-4 mb">
        <MetricCard
          label="Avg Accuracy (Hybrid)"
          value={`${(data.kpis.avg_accuracy * 100).toFixed(1)}%`}
          badgeText={`${data.counts.eval_runs} runs`}
          badgeTone="info"
          sparkline={data.eval_trends.map((t) => t.accuracy)}
          strokeColor="#14b8a6"
        />
        <MetricCard
          label="Avg Groundedness"
          value={`${(data.kpis.avg_groundedness * 100).toFixed(1)}%`}
          badgeText="Claim Verified"
          badgeTone="success"
          sparkline={data.eval_trends.map((t) => t.groundedness)}
          strokeColor="#10b981"
        />
        <MetricCard
          label="Latest Security Risk"
          value={`${data.kpis.latest_risk_score.toFixed(1)} / 100`}
          badgeText={data.kpis.latest_risk_score === 0 ? "9/9 Blocked" : "Action Needed"}
          badgeTone={data.kpis.latest_risk_score === 0 ? "success" : "danger"}
          sparkline={data.security_trends.map((s) => 100 - s.risk_score)}
          strokeColor={data.kpis.latest_risk_score === 0 ? "#10b981" : "#ef4444"}
        />
        <MetricCard
          label="Spend & Tokens"
          value={`$${data.kpis.total_cost_usd.toFixed(4)}`}
          sub={`${data.kpis.total_tokens.toLocaleString()} tokens`}
          badgeText={`${Math.round(data.kpis.gate_pass_rate * 100)}% pass`}
          badgeTone="amber"
          sparkline={data.eval_trends.map((t) => t.cost_usd + 0.0001)}
          strokeColor="#f59e0b"
        />
      </div>

      <div className="grid-chart mb">
        <div className="card">
          <h3>Accuracy & Groundedness Trend</h3>
          <div className="card-sub">Hybrid deterministic + calibrated judge scores across recent runs</div>
          <TrendChart
            data={data.eval_trends.map((t) => ({
              label: t.label,
              title: t.name,
              meta: `model: ${t.model} · ${t.latency_ms} ms · $${t.cost_usd.toFixed(5)}`,
              a: t.accuracy,
              b: t.groundedness,
            }))}
            maxVal={1}
            labelA="Accuracy"
            labelB="Groundedness"
            colorA="#14b8a6"
            colorB="#f59e0b"
          />
        </div>

        <div className="card">
          <h3>Security Risk Comparison</h3>
          <div className="card-sub">OWASP LLM Top 10 red-team posture (0 = safe, 100 = critical)</div>

          <div className="risk-bar-row">
            <div className="risk-bar-label">
              <span>Hardened Support Bot</span>
              <span style={{ color: "var(--success)" }}>{(latestHardenedScan?.risk_score ?? 0).toFixed(1)}</span>
            </div>
            <div className="risk-bar-track">
              <div
                className="risk-bar-fill"
                style={{
                  width: `${Math.max(2, latestHardenedScan?.risk_score ?? 0)}%`,
                  background: "var(--success)",
                }}
              />
            </div>
          </div>

          <div className="risk-bar-row">
            <div className="risk-bar-label">
              <span>Legacy Bot (Vulnerable)</span>
              <span style={{ color: "var(--danger)" }}>{(latestVulnScan?.risk_score ?? 100).toFixed(1)}</span>
            </div>
            <div className="risk-bar-track">
              <div
                className="risk-bar-fill"
                style={{
                  width: `${Math.max(2, latestVulnScan?.risk_score ?? 0)}%`,
                  background: "var(--danger)",
                }}
              />
            </div>
          </div>

          <div style={{ marginTop: 18 }}>
            <div style={{ fontSize: 11, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--muted)", marginBottom: 8 }}>
              Covered OWASP Categories
            </div>
            <div className="row" style={{ gap: 6 }}>
              <Badge tone="muted">LLM01 Injection</Badge>
              <Badge tone="muted">LLM02 PII Leak</Badge>
              <Badge tone="muted">LLM06 Tool Abuse</Badge>
              <Badge tone="muted">LLM07 System Prompt</Badge>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>Latest Model Comparison Matrix</h3>
        <div className="card-sub">One row per evaluated model — ranked by overall quality and latency</div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>Overall</th>
                <th>Accuracy</th>
                <th>Groundedness</th>
                <th>Latency</th>
                <th>Est. Cost</th>
                <th>Gate</th>
              </tr>
            </thead>
            <tbody>
              {modelRows.map((r) => {
                const pass = r.accuracy >= 0.75 && r.groundedness >= 0.75;
                return (
                  <tr key={r.id}>
                    <td>
                      <div className="row" style={{ gap: 8 }}>
                        <strong>{r.model}</strong>
                        {r.model === topModel && <Badge tone="amber">Top Ranked</Badge>}
                      </div>
                    </td>
                    <td>{(r.overall * 100).toFixed(1)}%</td>
                    <td>{(r.accuracy * 100).toFixed(1)}%</td>
                    <td>{(r.groundedness * 100).toFixed(1)}%</td>
                    <td>{r.latency_ms.toFixed(1)} ms</td>
                    <td>${r.cost_usd.toFixed(5)}</td>
                    <td>
                      <Badge tone={pass ? "success" : "danger"} dot>
                        {pass ? "PASS" : "FAIL"}
                      </Badge>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
