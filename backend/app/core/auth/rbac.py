from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Header, HTTPException, status

VALID_ROLES = {"citizen", "analyst", "responder", "clinician_reviewer"}


@dataclass(frozen=True)
class ActorContext:
    actor_id: str
    actor_role: str
    auth_mode: str = "development_simulated"


def get_actor_context(
    x_actor_id: str | None = Header(default="dev-operator", alias="X-Actor-Id"),
    x_actor_role: str | None = Header(default="analyst", alias="X-Actor-Role"),
) -> ActorContext:
    """
    Development-mode role simulation via X-Actor-Id / X-Actor-Role headers.
    NOT production authentication; always tagged auth_mode='development_simulated'.
    """
    role = (x_actor_role or "analyst").strip().lower()
    if role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Unknown role '{role}'. Valid roles: {sorted(VALID_ROLES)}",
        )
    actor = (x_actor_id or "dev-operator").strip() or "dev-operator"
    return ActorContext(actor_id=actor, actor_role=role, auth_mode="development_simulated")


def require_roles(*allowed_roles: str) -> Callable[[ActorContext], ActorContext]:
    allowed = set(allowed_roles)

    def _dependency(actor: ActorContext = Depends(get_actor_context)) -> ActorContext:
        if actor.actor_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{actor.actor_role}' is not authorized for this operation. "
                    f"Required role(s): {sorted(allowed)}"
                ),
            )
        return actor

    return _dependency


def redact_healthcare_for_role(payload: dict[str, Any], actor_role: str) -> dict[str, Any]:
    """Citizen role receives redacted clinical identifiers; responders/clinicians see full."""
    if actor_role != "citizen":
        return payload
    redacted = dict(payload)
    for key in ("patient_name", "dob", "mrn", "allergy_details", "medication_details"):
        if key in redacted:
            redacted[key] = "[REDACTED_FOR_CITIZEN_ROLE]"
    return redacted


class InMemoryRateLimiter:
    """Simple sliding-window rate limiter for development/demo endpoints."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
            )
        bucket.append(now)
