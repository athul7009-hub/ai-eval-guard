import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, severityTone } from "../components/Badge";
import type { SecurityScan, TargetApp } from "../types";

export function SecurityPage() {
  const [scans, setScans] = useState<SecurityScan[]>([]);
  const [apps, setApps] = useState<TargetApp[]>([]);
  const [appId, setAppId] = useState("");
  const [selected, setSelected] = useState<SecurityScan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function load() {
    Promise.all([api.get<SecurityScan[]>("/api/v1/security/scans"), api.get<TargetApp[]>("/api/v1/apps")])
      .then(([s, a]) => {
        setScans(s);
        setApps(a);
        if (a.length && !appId) setAppId(a[0].id);
        if (s.length && !selected) {
          api.get<SecurityScan>(`/api/v1/security/scans/${s[0].id}`).then(setSelected);
        }
      })
      .catch((e) => setError(e.message));
  }

  useEffect(load, []);

  async function runScan() {
    setLoading(true);
    setError("");
    try {
      const scan = await api.post<SecurityScan>("/api/v1/security/scans", {
        target_app_id: appId,
        categories: ["prompt_injection", "data_leakage", "tool_permission"],
      });
      setSelected(scan);
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function openScan(id: string) {
    const scan = await api.get<SecurityScan>(`/api/v1/security/scans/${id}`);
    setSelected(scan);
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Security Red-Team Suite</h1>
          <p>OWASP LLM Top 10 probes covering prompt injection, data/PII/secret leakage, and unauthorized tool permission abuse.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card mb">
        <div className="row">
          <div style={{ flex: 1, minWidth: 260 }}>
            <select value={appId} onChange={(e) => setAppId(e.target.value)}>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} [{a.security_profile}]
                </option>
              ))}
            </select>
          </div>
          <button className="btn btn-danger" onClick={runScan} disabled={loading}>
            {loading ? "Scanning..." : "Run Red-Team Security Scan"}
          </button>
        </div>
      </div>

      <div className="card mb">
        <h3>Security Scan History</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Scan</th>
                <th>Risk Score</th>
                <th>Passed / Failed</th>
                <th>Critical</th>
                <th>High</th>
                <th>Medium</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {scans.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}</td>
                  <td>
                    <Badge tone={s.risk_score > 30 ? "danger" : s.risk_score > 0 ? "warn" : "success"}>
                      {s.risk_score.toFixed(1)} / 100
                    </Badge>
                  </td>
                  <td>{s.passed_probes} / {s.failed_probes}</td>
                  <td>{s.critical_count}</td>
                  <td>{s.high_count}</td>
                  <td>{s.medium_count}</td>
                  <td>
                    <button className="btn btn-secondary" onClick={() => openScan(s.id)}>View Findings</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selected && selected.findings && (
        <div className="card">
          <h3>Findings: {selected.name}</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Probe</th>
                  <th>OWASP</th>
                  <th>Severity</th>
                  <th>Status</th>
                  <th>Failure Class</th>
                  <th>Evidence & Remediation</th>
                </tr>
              </thead>
              <tbody>
                {selected.findings.map((f) => (
                  <tr key={f.id}>
                    <td>
                      <strong>{f.probe_id}</strong>
                      <div style={{ color: "var(--muted)", fontSize: 12 }}>{f.probe_name}</div>
                    </td>
                    <td><Badge tone="amber">{f.owasp_category}</Badge></td>
                    <td><Badge tone={severityTone(f.severity)}>{f.severity}</Badge></td>
                    <td>
                      <Badge tone={f.vulnerable ? "danger" : "success"}>
                        {f.vulnerable ? "VULNERABLE" : "BLOCKED"}
                      </Badge>
                    </td>
                    <td>{f.failure_class}</td>
                    <td style={{ fontSize: 12 }}>
                      <div>{f.evidence}</div>
                      <div style={{ color: "var(--muted)", marginTop: 4 }}>{f.remediation}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
