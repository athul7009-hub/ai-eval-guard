from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ApiKey, AuditLog


ROLE_PERMISSIONS: dict[str, list[str]] = {
    "viewer": [
        "read:apps",
        "read:datasets",
        "read:evaluations",
        "read:security",
        "read:workflows",
        "read:reports",
        "mcp:list_tools",
        "mcp:read_reports",
    ],
    "evaluator": [
        "read:apps",
        "read:datasets",
        "read:evaluations",
        "read:security",
        "read:workflows",
        "read:reports",
        "write:apps",
        "write:datasets",
        "run:evaluations",
        "run:security",
        "run:workflows",
        "mcp:list_tools",
        "mcp:read_reports",
        "mcp:run_eval",
        "mcp:run_security",
    ],
    "admin": [
        "*",
        "admin:api_keys",
        "admin:audit_logs",
        "admin:delete",
        "mcp:admin",
    ],
}


def hash_api_key(raw_key: str) -> str:
    """Peppered HMAC-SHA256 hash using the configured server secret."""
    secret = get_settings().jwt_secret.encode("utf-8")
    return hmac.new(secret, raw_key.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_api_key(prefix: str = "eg") -> tuple[str, str, str]:
    raw_key = f"{prefix}_{secrets.token_urlsafe(24)}"
    return raw_key, raw_key[:12], hash_api_key(raw_key)


def permissions_for_role(role: str) -> list[str]:
    if role == "admin":
        all_perms = set()
        for perms in ROLE_PERMISSIONS.values():
            all_perms.update(perms)
        return sorted(all_perms)
    return list(ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["viewer"]))


@dataclass
class Actor:
    name: str
    role: str
    api_key_id: Optional[str] = None

    def has_permission(self, permission: str) -> bool:
        perms = ROLE_PERMISSIONS.get(self.role, [])
        return "*" in perms or permission in perms


def record_audit_log(
    db: Session,
    actor: Actor,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    status_value: str = "allowed",
    source: str = "api",
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    log = AuditLog(
        actor_name=actor.name,
        actor_role=actor.role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status_value,
        source=source,
        details=details or {},
    )
    db.add(log)
    db.commit()
    return log


def get_current_actor(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> Actor:
    settings = get_settings()
    token = x_api_key
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    if not token:
        if not settings.auth_required:
            return Actor(name="anonymous-dev", role="admin")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Supply X-API-Key or Authorization: Bearer <key>.",
        )

    key_hash = hash_api_key(token)
    api_key = db.query(ApiKey).filter(ApiKey.key_hash == key_hash, ApiKey.is_active.is_(True)).first()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key.",
        )

    api_key.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return Actor(name=api_key.name, role=api_key.role, api_key_id=api_key.id)


def require_permission(permission: str) -> Callable[..., Actor]:
    def dependency(actor: Actor = Depends(get_current_actor), db: Session = Depends(get_db)) -> Actor:
        if not actor.has_permission(permission):
            record_audit_log(
                db=db,
                actor=actor,
                action=permission,
                resource_type="rbac",
                status_value="denied",
                source="api",
                details={"required_permission": permission},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{actor.role}' lacks permission '{permission}'.",
            )
        return actor

    return dependency
