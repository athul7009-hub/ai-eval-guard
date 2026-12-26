import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge } from "../components/Badge";
import type { AuditLog } from "../types";

export function McpAndAuditPage({ role }: { role: string }) {
  const [tools, setTools] = useState<any[]>([]);
  const [selectedTool, setSelectedTool] = useState("list_target_apps");
  const [argsText, setArgsText] = useState("{}");
  const [callResult, setCallResult] = useState<any>(null);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [logError, setLogError] = useState("");
  const [error, setError] = useState("");

  function load() {
    setError("");
    setLogError("");
    api
      .get<any>("/api/v1/mcp/tools")
      .then((res) => setTools(res.tools || []))
      .catch((e) => setError(e.message));
    api
      .get<AuditLog[]>("/api/v1/auth/audit-logs?limit=40")
      .then(setLogs)
      .catch((e) => setLogError(e.message));
  }

  useEffect(load, [role]);

  async function invokeTool() {
    setError("");
    try {
      const parsed = JSON.parse(argsText || "{}");
      const res = await api.post("/api/v1/mcp/call", { tool_name: selectedTool, arguments: parsed });
      setCallResult(res);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>MCP Integration & RBAC Audit Logs</h1>
          <p>Switch roles in the sidebar (admin / evaluator / viewer) to verify live MCP tool permission enforcement.</p>
        </div>
        <Badge tone="amber">Active Role: {role}</Badge>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2 mb">
        <div className="card">
          <h3>Invoke MCP Tool</h3>
          <div className="field">
            <label>MCP Tool</label>
            <select value={selectedTool} onChange={(e) => setSelectedTool(e.target.value)}>
              {tools.map((t) => (
                <option key={t.name} value={t.name}>
                  {t.name} ({t["x-requiredPermission"]})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>JSON Arguments</label>
            <textarea value={argsText} onChange={(e) => setArgsText(e.target.value)} />
          </div>
          <button className="btn" onClick={invokeTool}>Execute MCP Tool Call</button>
        </div>

        <div className="card">
          <h3>MCP JSON-RPC Result</h3>
          {!callResult ? (
            <p style={{ color: "var(--muted)" }}>Call a tool to verify RBAC allow/deny behavior and audit logging.</p>
          ) : (
            <div>
              <div className="row mb">
                <Badge tone={callResult.is_error ? "danger" : "success"}>
                  {callResult.is_error ? "DENIED / ERROR" : "ALLOWED"}
                </Badge>
                <Badge tone="info">required: {callResult.required_permission}</Badge>
              </div>
              <div className="code-block">{callResult.response}</div>
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <h3>Security & MCP Audit Trail</h3>
        {logError ? (
          <div className="alert alert-error">Audit logs require admin role: {logError}</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Actor</th>
                  <th>Role</th>
                  <th>Source</th>
                  <th>Action</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td style={{ color: "var(--muted)", fontSize: 12 }}>{new Date(l.created_at).toLocaleTimeString()}</td>
                    <td>{l.actor_name}</td>
                    <td><Badge tone="amber">{l.actor_role}</Badge></td>
                    <td><Badge tone="muted">{l.source}</Badge></td>
                    <td>{l.action}</td>
                    <td><Badge tone={l.status === "allowed" ? "success" : "danger"}>{l.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
