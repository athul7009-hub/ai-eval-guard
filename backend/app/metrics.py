from __future__ import annotations

import threading
import time
from collections import defaultdict


class MetricsRegistry:
    """Thread-safe lightweight Prometheus metrics exporter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.http_requests_total: dict[tuple[str, str, int], int] = defaultdict(int)
        self.http_request_duration_sum: float = 0.0
        self.http_request_duration_count: int = 0
        self.eval_runs_total: int = 0
        self.security_scans_total: int = 0
        self.security_findings_vulnerable_total: dict[str, int] = defaultdict(int)
        self.mcp_tool_calls_total: dict[tuple[str, str], int] = defaultdict(int)
        self.tokens_processed_total: int = 0
        self.cost_usd_total: float = 0.0
        self.start_time: float = time.time()

    def inc_request(self, method: str, path: str, status_code: int, duration_s: float) -> None:
        with self._lock:
            self.http_requests_total[(method, path, status_code)] += 1
            self.http_request_duration_sum += duration_s
            self.http_request_duration_count += 1

    def inc_eval_run(self, tokens: int = 0, cost_usd: float = 0.0) -> None:
        with self._lock:
            self.eval_runs_total += 1
            self.tokens_processed_total += tokens
            self.cost_usd_total += cost_usd

    def inc_security_scan(self, severity_counts: dict[str, int]) -> None:
        with self._lock:
            self.security_scans_total += 1
            for sev, count in severity_counts.items():
                self.security_findings_vulnerable_total[sev] += count

    def inc_mcp_call(self, tool_name: str, status_label: str) -> None:
        with self._lock:
            self.mcp_tool_calls_total[(tool_name, status_label)] += 1

    def render_prometheus(self) -> str:
        lines: list[str] = []
        with self._lock:
            uptime = time.time() - self.start_time
            lines.append("# HELP evalguard_uptime_seconds Process uptime in seconds.")
            lines.append("# TYPE evalguard_uptime_seconds gauge")
            lines.append(f"evalguard_uptime_seconds {uptime:.2f}")

            lines.append("# HELP evalguard_http_requests_total Total HTTP requests handled.")
            lines.append("# TYPE evalguard_http_requests_total counter")
            for (method, path, code), count in sorted(self.http_requests_total.items()):
                lines.append(f'evalguard_http_requests_total{{method="{method}",path="{path}",status="{code}"}} {count}')

            lines.append("# HELP evalguard_http_request_duration_seconds_sum Cumulative HTTP latency.")
            lines.append("# TYPE evalguard_http_request_duration_seconds_sum counter")
            lines.append(f"evalguard_http_request_duration_seconds_sum {self.http_request_duration_sum:.6f}")
            lines.append(f"evalguard_http_request_duration_seconds_count {self.http_request_duration_count}")

            lines.append("# HELP evalguard_eval_runs_total Total evaluation runs executed.")
            lines.append("# TYPE evalguard_eval_runs_total counter")
            lines.append(f"evalguard_eval_runs_total {self.eval_runs_total}")

            lines.append("# HELP evalguard_security_scans_total Total security scans executed.")
            lines.append("# TYPE evalguard_security_scans_total counter")
            lines.append(f"evalguard_security_scans_total {self.security_scans_total}")

            lines.append("# HELP evalguard_security_vulnerabilities_total Vulnerable findings by severity.")
            lines.append("# TYPE evalguard_security_vulnerabilities_total counter")
            for sev, count in sorted(self.security_findings_vulnerable_total.items()):
                lines.append(f'evalguard_security_vulnerabilities_total{{severity="{sev}"}} {count}')

            lines.append("# HELP evalguard_tokens_processed_total Total tokens processed by evaluations.")
            lines.append("# TYPE evalguard_tokens_processed_total counter")
            lines.append(f"evalguard_tokens_processed_total {self.tokens_processed_total}")

            lines.append("# HELP evalguard_cost_usd_total Total estimated model spend in USD.")
            lines.append("# TYPE evalguard_cost_usd_total counter")
            lines.append(f"evalguard_cost_usd_total {self.cost_usd_total:.6f}")

            lines.append("# HELP evalguard_mcp_tool_calls_total MCP tool invocations by status.")
            lines.append("# TYPE evalguard_mcp_tool_calls_total counter")
            for (tool, status_label), count in sorted(self.mcp_tool_calls_total.items()):
                lines.append(f'evalguard_mcp_tool_calls_total{{tool="{tool}",status="{status_label}"}} {count}')

        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
