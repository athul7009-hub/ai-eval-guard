from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeEndpointError(ValueError):
    """Raised when an outbound connector endpoint violates SSRF policy."""


_BLOCKED_HOSTNAMES = {
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "fd00:ec2::254",
}


def validate_endpoint_url(
    endpoint_url: str,
    allow_private: bool = False,
    allowlist: list[str] | None = None,
) -> str:
    """Validates an external AI target URL against common SSRF vectors.

    Always rejects non-HTTP(S) schemes, cloud metadata hosts, link-local,
    multicast, and unspecified addresses. In production (`allow_private=False`),
    also rejects loopback and RFC1918/private IP ranges unless explicitly allowlisted.
    """
    raw = (endpoint_url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        raise UnsafeEndpointError(f"Unsupported URL scheme '{parsed.scheme}'. Only http and https are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise UnsafeEndpointError("Endpoint URL must include a valid hostname.")

    allowed_hosts = {h.strip().lower() for h in (allowlist or []) if h.strip()}
    if host in allowed_hosts:
        return raw

    if host in _BLOCKED_HOSTNAMES:
        raise UnsafeEndpointError(f"Blocked metadata endpoint host '{host}'.")

    # Reject literal dangerous IPs immediately
    try:
        ip = ipaddress.ip_address(host)
        _check_ip(ip, host, allow_private)
        return raw
    except ValueError:
        pass

    # In production mode, check DNS resolution so hostnames can't alias internal/metadata IPs
    if not allow_private:
        if host == "localhost":
            raise UnsafeEndpointError("Loopback host 'localhost' is blocked when private endpoints are disallowed.")
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror:
            return raw  # Let HTTP client report DNS failure normally
        for info in infos:
            resolved_ip = ipaddress.ip_address(info[4][0])
            _check_ip(resolved_ip, host, allow_private=False)

    return raw


def _check_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, host: str, allow_private: bool) -> None:
    if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        raise UnsafeEndpointError(f"Blocked unsafe IP address '{ip}' for host '{host}'.")
    if not allow_private and (ip.is_private or ip.is_loopback or ip.is_reserved):
        raise UnsafeEndpointError(f"Private or loopback IP '{ip}' is blocked by SSRF policy.")
