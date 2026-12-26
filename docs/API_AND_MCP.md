# API & MCP Reference

## Authentication
Pass an API key on every `/api/v1/*` request via either header:
- `X-API-Key: <your-key>`
- `Authorization: Bearer <your-key>`

## Core REST Endpoints
| Area | Method | Path | Permission |
| --- | --- | --- | --- |
| Health | `GET` | `/health`, `/ready`, `/metrics` | public |
| Auth | `GET` | `/api/v1/auth/whoami` | authenticated |
| Auth | `GET/POST/DELETE` | `/api/v1/auth/api-keys` | `admin:api_keys` |
| Audit | `GET` | `/api/v1/auth/audit-logs` | `admin:audit_logs` |
| Apps | `GET/POST` | `/api/v1/apps` | `read:apps` / `write:apps` |
| Manual Test | `POST` | `/api/v1/apps/{app_id}/manual-test` | `run:evaluations` |
| Datasets | `GET/POST` | `/api/v1/datasets` | `read:datasets` / `write:datasets` |
| Versioning | `POST` | `/api/v1/datasets/{id}/versions` | `write:datasets` |
| Auto-Gen | `POST` | `/api/v1/datasets/versions/{id}/generate` | `write:datasets` |
| Evaluations | `GET/POST` | `/api/v1/evaluations`, `/api/v1/evaluations/run` | `read` / `run:evaluations` |
| Run Diff | `GET` | `/api/v1/evaluations/{base}/diff/{cand}` | `read:evaluations` |
| Gate | `POST` | `/api/v1/evaluations/regression-gate` | `read:evaluations` |
| Security | `GET/POST` | `/api/v1/security/probes`, `/api/v1/security/scans` | `read` / `run:security` |
| Workflows | `GET/POST` | `/api/v1/workflows`, `/api/v1/workflows/run`, `/api/v1/workflows/compare` | `read` / `run:workflows` |
| MCP Bridge | `GET/POST` | `/api/v1/mcp/tools`, `/api/v1/mcp/call` | authenticated + per-tool RBAC |
| Reports | `GET` | `/api/v1/reports/overview`, `/api/v1/reports/export?fmt=json|markdown` | `read:reports` |

## MCP Server (stdio JSON-RPC 2.0)
Run directly with any MCP-compatible host:
```bash
cd backend
MCP_ROLE=evaluator python -m mcp_server.server
```

### Exposed MCP Tools
| Tool | Required Permission | Viewer | Evaluator | Admin |
| --- | --- | :---: | :---: | :---: |
| `list_target_apps` | `mcp:read_reports` | Allow | Allow | Allow |
| `list_datasets` | `mcp:read_reports` | Allow | Allow | Allow |
| `get_report` | `mcp:read_reports` | Allow | Allow | Allow |
| `check_regression_gate` | `mcp:read_reports` | Allow | Allow | Allow |
| `run_evaluation` | `mcp:run_eval` | Deny | Allow | Allow |
| `run_security_scan` | `mcp:run_security` | Deny | Allow | Allow |
| `list_audit_logs` | `mcp:admin` | Deny | Deny | Allow |
