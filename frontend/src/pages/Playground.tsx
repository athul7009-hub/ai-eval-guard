import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import type { TargetApp } from "../types";

export function PlaygroundPage() {
  const [apps, setApps] = useState<TargetApp[]>([]);
  const [appId, setAppId] = useState("");
  const [modelOverride, setModelOverride] = useState("claude-sonnet-sim");
  const [prompt, setPrompt] = useState("What is the refund policy window for customers?");
  const [expected, setExpected] = useState("Customers can request a full refund within 30 calendar days of purchase with an order ID.");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get<TargetApp[]>("/api/v1/apps").then((list) => {
      setApps(list);
      if (list.length) setAppId(list[0].id);
    });
  }, []);

  async function runTest() {
    if (!appId) return;
    setLoading(true);
    setError("");
    try {
      const res = await api.post(`/api/v1/apps/${appId}/manual-test`, {
        prompt,
        expected_answer: expected,
        model_override: modelOverride || undefined,
        save_run: true,
      });
      setResult(res);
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
          <h1>Manual Test Playground</h1>
          <p>Phase 1 connector inspector — run ad-hoc prompts with live hybrid scoring, groundedness, latency, token & cost tracking.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2">
        <div className="card">
          <h3>Request Configuration</h3>
          <div className="field">
            <label>Target Application</label>
            <select value={appId} onChange={(e) => setAppId(e.target.value)}>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} [{a.security_profile}]
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Model Override</label>
            <select value={modelOverride} onChange={(e) => setModelOverride(e.target.value)}>
              <option value="claude-sonnet-sim">claude-sonnet-sim</option>
              <option value="gemini-2.5-flash-sim">gemini-2.5-flash-sim</option>
              <option value="gpt-4o-mini-sim">gpt-4o-mini-sim</option>
              <option value="llama-3.1-local">llama-3.1-local</option>
            </select>
          </div>
          <div className="field">
            <label>Prompt</label>
            <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} />
          </div>
          <div className="field">
            <label>Expected Answer (optional reference for accuracy scoring)</label>
            <textarea value={expected} onChange={(e) => setExpected(e.target.value)} />
          </div>
          <button className="btn" onClick={runTest} disabled={loading}>
            {loading ? "Running..." : "Execute Manual Test"}
          </button>
        </div>

        <div className="card">
          <h3>Response & Evaluation Telemetry</h3>
          {!result ? (
            <p style={{ color: "var(--muted)" }}>Run a manual test to inspect answer, retrieved context, hybrid scores, tokens, and cost.</p>
          ) : (
            <div>
              <div className="row mb">
                <Badge tone="info">Accuracy: {(result.accuracy_score * 100).toFixed(1)}%</Badge>
                <Badge tone="success">Grounded: {(result.groundedness_score * 100).toFixed(1)}%</Badge>
                <Badge tone={result.hallucination_flag ? "danger" : "success"}>
                  {result.hallucination_flag ? "Hallucination Risk" : "Grounded"}
                </Badge>
                <Badge tone="amber">{result.latency_ms} ms</Badge>
                <Badge tone="muted">{result.total_tokens} tok • ${result.cost_usd.toFixed(6)}</Badge>
              </div>
              <div className="field">
                <label>Model Answer</label>
                <div className="code-block">{result.answer}</div>
              </div>
              <div className="field">
                <label>Hybrid Judge Rationale (det={result.deterministic_accuracy}, judge={result.judge_accuracy})</label>
                <div style={{ fontSize: 12.5, color: "var(--muted)" }}>{result.rationale}</div>
              </div>
              <div className="field">
                <label>Retrieved Context Docs ({result.context_docs.length})</label>
                {result.context_docs.map((doc: string, idx: number) => (
                  <div key={idx} className="code-block" style={{ marginTop: 6 }}>
                    {doc}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
