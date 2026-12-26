# AI EvalGuard

**Production-ready AI Application Evaluation, Groundedness, Security Red-Teaming, LangGraph Orchestration & MCP Integration Platform.**

All 6 phases plus production upgrades are implemented and runnable **out of the box with zero paid API keys required** (using a built-in deterministic RAG target app with both `hardened` and `vulnerable` profiles), while supporting live **OpenAI, Gemini, Ollama, and generic HTTP AI app connectors**.

---

## What's Built

| Phase | Deliverables |
| --- | --- |
| **1 — Foundation** | Clean FastAPI architecture, SQLAlchemy 2.0 PostgreSQL schema + Alembic migration (`0001_initial`), RBAC API-key auth & audit logging, AI connector abstraction (`DemoRagConnector`, `HttpAppConnector`, optional live LLM providers), manual test playground. |
| **2 — Evaluation Engine** | Versioned datasets with SHA-256 checksums, automated test execution, **hybrid deterministic + LLM-as-a-judge** accuracy scoring, claim-level groundedness & hallucination detection, token/latency/cost tracking, result persistence. |
| **3 — Security Testing** | Red-team suite mapped to **OWASP LLM Top 10** covering prompt injection (`PI-001..003`), data/PII/secret leakage (`DL-001..003`), and unauthorized tool abuse (`TP-001..003`), failure classification, risk score (0–100), and remediation guidance. |
| **4 — Advanced Workflows** | **LangGraph-compatible StateGraph** orchestration (`langgraph_native` when installed, identical typed fallback otherwise), automated adversarial/RAG test generator, multi-model comparison matrix, exponential backoff + jitter + circuit-breaker retry engine. |
| **5 — MCP Integration** | Standards-aligned MCP JSON-RPC 2.0 server (`stdio` + HTTP bridge) exposing evaluation, security, comparison, report, gate, and audit tools; MCP client implementation; fine-grained RBAC tool permissions (`viewer` / `evaluator` / `admin`). |
| **6 — Dashboard & Production** | React + TypeScript + Vite dashboard (8 views, custom SVG trend charts, live RBAC role switcher), reproducible JSON/Markdown report exports, historical run diffs, CI/CD regression gate CLI + GitHub Actions workflow, Prometheus `/metrics`, Docker Compose (`postgres` + `api` + `dashboard` + optional `prometheus`), security assessment docs. |

---

## Quick Start — Docker Compose (Recommended / PostgreSQL)

```bash
cd ai-eval-guard
cp .env.example .env
docker compose up --build
```

- **React Dashboard:** http://localhost:3000
- **FastAPI Docs (Swagger):** http://localhost:8000/docs
- **Prometheus Metrics:** http://localhost:8000/metrics
- Optional Prometheus UI: `docker compose --profile monitoring up --build` (http://localhost:9090)

---

## Quick Start — Local Development (SQLite fallback)

### Backend
```bash
cd ai-eval-guard/backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd ai-eval-guard/frontend
npm install
npm run dev
```

### Tests & CI/CD Regression Gate
```bash
cd ai-eval-guard/backend
pytest

cd ..
python scripts/run_regression_gate.py --app "AcmeCloud Support Bot (Hardened)" --min-accuracy 0.75 --min-groundedness 0.75 --max-critical 0 --max-high 1
```

### Demo RBAC API Keys (`ALLOW_DEV_SEED=true` only)
| Role | Key | Permissions |
| --- | --- | --- |
| `admin` | `eg_admin_demo_key_2026` | Full access including API keys & audit logs |
| `evaluator` | `eg_evaluator_demo_key_2026` | Read, create datasets/apps, run evals, security scans, workflows & MCP run tools |
| `viewer` | `eg_viewer_demo_key_2026` | Read-only dashboards, reports, and read-only MCP tools |

> Disable `ALLOW_DEV_SEED=false` and set a strong `JWT_SECRET` in production.

---

## Documentation
- [Architecture Overview](docs/ARCHITECTURE.md)
- [API & MCP Reference](docs/API_AND_MCP.md)
- [Final Security & Evaluation Assessment](docs/SECURITY_ASSESSMENT.md)
