import { useState } from "react";
import { DEMO_KEYS, DEMO_MODE } from "../api";
import { Badge } from "./Badge";

interface ApiKeyModalProps {
  currentRole: "admin" | "evaluator" | "viewer";
  onSelectRole: (role: "admin" | "evaluator" | "viewer", customKey?: string) => void;
  onClose: () => void;
}

const ROLE_META: { id: "admin" | "evaluator" | "viewer"; title: string; desc: string }[] = [
  { id: "admin", title: "admin", desc: "Full access — API keys, audit logs, evals, security, MCP admin" },
  { id: "evaluator", title: "evaluator", desc: "Run evaluations, security scans, workflows & MCP run tools" },
  { id: "viewer", title: "viewer", desc: "Read-only dashboards, exports & read-only MCP tools" },
];

export function ApiKeyModal({ currentRole, onSelectRole, onClose }: ApiKeyModalProps) {
  const [customKey, setCustomKey] = useState("");

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h3>Switch Role / API Key</h3>
        <p style={{ color: "var(--muted)", fontSize: 12.5, marginTop: 0, marginBottom: 14 }}>
          {DEMO_MODE
            ? "Live RBAC control — switch demo personas or paste a custom key to verify API and MCP permissions."
            : "Production mode — preset demo keys are disabled. Paste an issued EvalGuard API key below."}
        </p>

        {DEMO_MODE &&
          ROLE_META.map((r) => (
            <button
              key={r.id}
              className={`role-option ${currentRole === r.id ? "selected" : ""}`}
              onClick={() => {
                onSelectRole(r.id, DEMO_KEYS[r.id]);
                onClose();
              }}
            >
              <div>
                <div style={{ fontWeight: 700, fontSize: 13 }}>{r.title}</div>
                <div style={{ fontSize: 11.5, color: "var(--muted)" }}>{r.desc}</div>
              </div>
              {currentRole === r.id && <Badge tone="info">Active</Badge>}
            </button>
          ))}

        <div className="field mt">
          <label>Or paste a custom API key</label>
          <input
            placeholder="eg_..."
            value={customKey}
            onChange={(e) => setCustomKey(e.target.value)}
          />
        </div>

        <div className="row" style={{ justifyContent: "flex-end" }}>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button
            className="btn"
            disabled={!customKey.trim()}
            onClick={() => {
              onSelectRole(currentRole, customKey.trim());
              onClose();
            }}
          >
            Apply Custom Key
          </button>
        </div>
      </div>
    </div>
  );
}
