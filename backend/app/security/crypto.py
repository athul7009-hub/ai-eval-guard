from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


def _get_fernet() -> Fernet:
    """Derives a valid 32-byte URL-safe Fernet key from ENCRYPTION_KEY (or jwt_secret)."""
    settings = get_settings()
    raw_secret = (settings.encryption_key or settings.jwt_secret).encode("utf-8")
    digest = hashlib.sha256(raw_secret).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_headers(headers: dict[str, str]) -> str:
    payload = json.dumps(headers, sort_keys=True).encode("utf-8")
    return _get_fernet().encrypt(payload).decode("utf-8")


def decrypt_headers(token: str) -> dict[str, str]:
    if not token:
        return {}
    try:
        raw = _get_fernet().decrypt(token.encode("utf-8"))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (InvalidToken, json.JSONDecodeError):
        return {}


def seal_app_config(config_json: dict[str, Any] | None) -> dict[str, Any]:
    """Encrypts plaintext `headers` inside target_app.config_json before DB write."""
    cfg = dict(config_json or {})
    headers = cfg.pop("headers", None)
    if isinstance(headers, dict) and headers:
        cfg["headers_encrypted"] = encrypt_headers(headers)
        cfg["headers_configured"] = True
        cfg["header_keys"] = sorted(str(k) for k in headers.keys())
    return cfg


def unseal_connector_headers(config_json: dict[str, Any] | None) -> dict[str, str]:
    """Decrypts headers strictly in-memory for outbound HttpAppConnector calls."""
    cfg = config_json or {}
    enc = cfg.get("headers_encrypted")
    if isinstance(enc, str) and enc:
        return decrypt_headers(enc)
    # Backward compatibility for unsealed legacy rows
    raw = cfg.get("headers")
    return raw if isinstance(raw, dict) else {}


def mask_app_config(config_json: dict[str, Any] | None) -> dict[str, Any]:
    """Strips ciphertext and plaintext headers before returning TargetApp JSON via API."""
    cfg = dict(config_json or {})
    has_enc = bool(cfg.pop("headers_encrypted", None))
    has_raw = bool(cfg.pop("headers", None))
    if has_enc or has_raw:
        cfg["headers_configured"] = True
    return cfg
