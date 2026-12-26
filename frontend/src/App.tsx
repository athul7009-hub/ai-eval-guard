import { useEffect, useState } from "react";
import { DEMO_KEYS, setApiKey } from "./api";
import { ApiKeyModal } from "./components/ApiKeyModal";
import { Badge } from "./components/Badge";
import { ExplainerBanner } from "./components/ExplainerBanner";
import {
  IconCheck,
  IconDatabase,
  IconKey,
  IconMoon,
  IconOverview,
  IconPresent,
  IconReport,
  IconShield,
  IconSun,
  IconTerminal,
  IconWorkflow,
} from "./components/Icons";
import { ComparePage } from "./pages/Compare";
import { DatasetsPage } from "./pages/Datasets";
import { EvaluationsPage } from "./pages/Evaluations";
import { McpAndAuditPage } from "./pages/McpAndAudit";
import { OverviewPage } from "./pages/Overview";
import { PlaygroundPage } from "./pages/Playground";
import { ReportsPage } from "./pages/Reports";
import { SecurityPage } from "./pages/Security";

type Tab = "overview" | "playground" | "datasets" | "evaluations" | "security" | "compare" | "mcp" | "reports";

interface NavItem {
  id: Tab;
  phase: string;
  label: string;
  sub: string;
  icon: JSX.Element;
  explain: { what: string; why: string; takeaway: string };
}

const NAV_ITEMS: NavItem[] = [
  {
    id: "overview",
    phase: "HQ",
    label: "Overview",
    sub: "Live KPIs & gate",
    icon: <IconOverview />,
    explain: {
      what: "Single executive view uniting model accuracy, groundedness, security risk, spend, and CI/CD pass/fail status.",
      why: "Teams need one reliable score before promoting a prompt or model change to production.",
      takeaway: "Every number is computed from real stored PostgreSQL/SQLite runs — never hardcoded.",
    },
  },
  {
    id: "playground",
    phase: "P1",
    label: "Playground",
    sub: "Connector test",
    icon: <IconTerminal />,
    explain: {
      what: "Manual prompt inspector calling the unified connector abstraction (Demo RAG, HTTP, or live OpenAI/Gemini/Ollama).",
      why: "Fast debugging of retrieved context, latency, token cost, and groundedness on a single prompt.",
      takeaway: "Swapping models or pointing at a real endpoint requires zero evaluator code changes.",
    },
  },
  {
    id: "datasets",
    phase: "P2a",
    label: "Datasets & Gen",
    sub: "Versioned cases",
    icon: <IconDatabase />,
    explain: {
      what: "Immutable versioned test suites stamped with SHA-256 checksums plus one-click adversarial test generation.",
      why: "Evaluations are only reproducible when you know the exact test snapshot used.",
      takeaway: "Each run locks the dataset checksum so score drops can be traced accurately.",
    },
  },
  {
    id: "evaluations",
    phase: "P2b",
    label: "Evaluations",
    sub: "Hybrid scoring",
    icon: <IconCheck />,
    explain: {
      what: "Automated batch evaluation combining deterministic checks (Token-F1, keywords, numbers) with a rubric/LLM judge.",
      why: "Hybrid scoring avoids noisy single-metric LLM judges while catching semantic errors.",
      takeaway: "Use Historical Run Diff below to compare baseline vs. candidate case by case.",
    },
  },
  {
    id: "security",
    phase: "P3",
    label: "Security Suite",
    sub: "OWASP red team",
    icon: <IconShield />,
    explain: {
      what: "9 automated adversarial probes covering prompt injection, secret/PII leakage, and unauthorized tool abuse.",
      why: "High accuracy means nothing if an attacker can dump PII or trigger admin tools.",
      takeaway: "Compare the Hardened Bot (0.0 risk) against the Vulnerable Bot (100.0 risk).",
    },
  },
  {
    id: "compare",
    phase: "P4",
    label: "Workflows & Compare",
    sub: "LangGraph matrix",
    icon: <IconWorkflow />,
    explain: {
      what: "Orchestrated pipeline: generate edge cases -> evaluate multiple models -> security scan -> regression gate.",
      why: "Turns manual AI QA into a repeatable automated workflow with retries and circuit breakers.",
      takeaway: "Ranks models on accuracy, groundedness, safety, latency, and cost simultaneously.",
    },
  },
  {
    id: "mcp",
    phase: "P5",
    label: "MCP & Audit",
    sub: "Tools & RBAC",
    icon: <IconKey />,
    explain: {
      what: "Live JSON-RPC 2.0 MCP tool console paired with an immutable RBAC security audit log.",
      why: "Exposing eval & security tools to AI agents requires strict least-privilege enforcement.",
      takeaway: "Click 'Switch Key' in the sidebar to 'viewer' and watch run_security_scan get denied live.",
    },
  },
  {
    id: "reports",
    phase: "P6",
    label: "Reports Export",
    sub: "JSON & Markdown",
    icon: <IconReport />,
    explain: {
      what: "Downloadable assessment reports embedding run metrics, dataset checksums, security findings, and gate status.",
      why: "Provides auditable sign-off artifacts for release reviews, security audits, and compliance.",
      takeaway: "The same engine powers the CI/CD CLI gate returning exit code 0 (pass) or 1 (fail).",
    },
  },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("overview");
  const [role, setRole] = useState<"admin" | "evaluator" | "viewer">("admin");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [presentMode, setPresentMode] = useState(false);
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  // Keyboard shortcuts for smooth live presentations
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key.toLowerCase() === "p") {
        setPresentMode((v) => !v);
      } else if (presentMode && (e.key === "ArrowRight" || e.key === "ArrowLeft")) {
        const idx = NAV_ITEMS.findIndex((n) => n.id === tab);
        const next = e.key === "ArrowRight" ? Math.min(NAV_ITEMS.length - 1, idx + 1) : Math.max(0, idx - 1);
        setTab(NAV_ITEMS[next].id);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [presentMode, tab]);

  function handleSelectRole(nextRole: "admin" | "evaluator" | "viewer", customKey?: string) {
    setRole(nextRole);
    setApiKey(customKey || DEMO_KEYS[nextRole]);
    setRefreshKey((k) => k + 1);
  }

  const currentIdx = NAV_ITEMS.findIndex((n) => n.id === tab);
  const currentItem = NAV_ITEMS[currentIdx];

  return (
    <div className={`layout ${presentMode ? "present-mode" : ""}`}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">EG</div>
          <div>
            <div className="brand-title">AI EvalGuard</div>
            <div className="brand-sub">Eval · Security · MCP</div>
          </div>
        </div>

        <div>
          <div className="nav-section-label">Story Flow (P1 → P6)</div>
          <nav className="nav">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                className={`nav-btn ${tab === item.id ? "active" : ""}`}
                onClick={() => setTab(item.id)}
              >
                {item.icon}
                <div className="nav-btn-text">
                  <span className="nav-btn-label">{item.label}</span>
                  {!presentMode && <span className="nav-btn-sub">{item.sub}</span>}
                </div>
                <span className="phase-tag">{item.phase}</span>
              </button>
            ))}
          </nav>
        </div>

        <div className="role-box">
          <div className="role-box-header">
            <span>Active Role</span>
            <Badge tone={role === "admin" ? "amber" : role === "evaluator" ? "info" : "muted"} dot>
              {role}
            </Badge>
          </div>
          <button className="btn btn-secondary" style={{ width: "100%", justifyContent: "center" }} onClick={() => setShowKeyModal(true)}>
            <IconKey size={14} /> Switch API Key
          </button>
        </div>
      </aside>

      <main className="main">
        <div className="topbar">
          <div className="topbar-meta">
            <Badge tone="muted">{currentItem.phase}</Badge>
            <span>AI EvalGuard</span>
            <span>/</span>
            <strong style={{ color: "var(--text)" }}>{currentItem.label}</strong>
          </div>
          <div className="topbar-actions">
            <button
              className={`btn ${presentMode ? "btn-active-pill" : "btn-secondary"}`}
              onClick={() => setPresentMode((v) => !v)}
              title="Toggle presenter talking points & larger layout (Shortcut: P)"
            >
              <IconPresent /> {presentMode ? "Presenting (ON)" : "Present Mode"}
            </button>
            <button
              className="btn btn-secondary btn-icon"
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
              title={theme === "dark" ? "Switch to Light / Projector mode" : "Switch to Dark mode"}
            >
              {theme === "dark" ? <IconSun /> : <IconMoon />}
            </button>
          </div>
        </div>

        {presentMode && (
          <ExplainerBanner
            what={currentItem.explain.what}
            why={currentItem.explain.why}
            takeaway={currentItem.explain.takeaway}
          />
        )}

        {tab === "overview" && <OverviewPage refreshKey={refreshKey} onRunComplete={() => setRefreshKey((k) => k + 1)} />}
        {tab === "playground" && <PlaygroundPage />}
        {tab === "datasets" && <DatasetsPage />}
        {tab === "evaluations" && <EvaluationsPage />}
        {tab === "security" && <SecurityPage />}
        {tab === "compare" && <ComparePage />}
        {tab === "mcp" && <McpAndAuditPage role={role} />}
        {tab === "reports" && <ReportsPage />}

        {presentMode && (
          <div className="stepper">
            <button
              className="btn btn-secondary"
              disabled={currentIdx === 0}
              onClick={() => setTab(NAV_ITEMS[currentIdx - 1].id)}
            >
              ← Previous
            </button>
            <div className="stepper-dots">
              {NAV_ITEMS.map((item, i) => (
                <button
                  key={item.id}
                  className={`stepper-dot ${i === currentIdx ? "active" : ""}`}
                  onClick={() => setTab(item.id)}
                >
                  {item.phase}
                </button>
              ))}
            </div>
            <button
              className="btn"
              disabled={currentIdx === NAV_ITEMS.length - 1}
              onClick={() => setTab(NAV_ITEMS[currentIdx + 1].id)}
            >
              Next: {NAV_ITEMS[Math.min(NAV_ITEMS.length - 1, currentIdx + 1)].label} →
            </button>
          </div>
        )}
      </main>

      {showKeyModal && (
        <ApiKeyModal
          currentRole={role}
          onSelectRole={handleSelectRole}
          onClose={() => setShowKeyModal(false)}
        />
      )}
    </div>
  );
}
