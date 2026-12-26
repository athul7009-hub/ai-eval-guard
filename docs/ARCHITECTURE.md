# Architecture Overview

AI EvalGuard uses a modular, layered backend paired with a lightweight React dashboard and a standards-aligned MCP server.

```text
React Dashboard (Vite / Nginx)
        │  X-API-Key (RBAC: admin / evaluator / viewer)
        ▼
FastAPI Control Plane (/api/v1/*, /health, /ready, /metrics)
  ├── Auth & Audit Middleware (API key SHA-256 hashing, security headers, Prometheus)
  ├── Connectors (DemoRagConnector [hardened/vulnerable], HttpAppConnector, live LLM hooks)
  ├── Evaluation Engine (Deterministic + Calibrated/LLM Judge, Groundedness, Cost/Latency)
  ├── Security Red-Team Suite (Prompt Injection, Data Leakage, Tool Abuse -> OWASP LLM Top 10)
  ├── Workflow Orchestrator (LangGraph StateGraph + Auto Test Gen + Model Comparison + Retry/CB)
  ├── Reports & Regression Gate (JSON/Markdown export, run diffing, CI exit codes)
  └── MCP Server Bridge (JSON-RPC 2.0 + stdio + RBAC tool policies)
        │
        ▼
SQLAlchemy 2.0 + Alembic (PostgreSQL 16 in Docker, SQLite fallback locally)
```

## Key Design Decisions

1. **Zero-Key Determinism with Live Upgrade Path**: The built-in `DemoRagConnector` simulates realistic multi-model quality/latency/cost tradeoffs and both hardened and vulnerable security postures so CI tests and demos run reliably offline. Providing `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `OLLAMA_BASE_URL` seamlessly activates live inference and LLM-as-a-judge scoring.
2. **Versioned Datasets & Reproducibility**: Every `DatasetVersion` computes a deterministic SHA-256 checksum over its test cases and records that checksum inside each `EvalRun` metadata snapshot.
3. **Defense-in-Depth Auth & MCP Permissions**: Both HTTP endpoints and MCP tool calls enforce explicit RBAC checks and persist `allowed` / `denied` / `error` entries to `audit_logs`.
4. **Resilience**: External and target invocations run inside `execute_with_retry` supporting exponential backoff, jitter, and a `SimpleCircuitBreaker`.
