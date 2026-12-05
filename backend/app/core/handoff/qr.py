from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.action_proposal import ActionProposal
from app.models.qr_token import QRTokenRecord

_DEV_SIGNING_SECRET = os.environ.get(
    "PROTOCOL_ZERO_QR_SECRET", "protocol-zero-dev-hmac-secret-do-not-use-in-prod"
)


@dataclass(frozen=True)
class QRTokenPayload:
    jti: str
    action_id: str
    issued_to_role: str
    scope: str
    exp: int


def _sign_b64(data_b64: str) -> str:
    sig = hmac.new(
        _DEV_SIGNING_SECRET.encode("utf-8"),
        data_b64.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")


def issue_qr_token(
    db: Session,
    *,
    action: ActionProposal,
    issued_to_role: str,
    ttl_minutes: int = 15,
) -> tuple[str, QRTokenRecord]:
    if action.gate_status not in {"ready_for_approval", "approved", "acknowledged"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot issue handoff QR while action gate_status is '{action.gate_status}'."
            ),
        )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)
    jti = uuid.uuid4()

    record = QRTokenRecord(
        jti=jti,
        action_id=action.id,
        issued_to_role=issued_to_role,
        expires_at=expires_at,
        revoked=False,
    )
    db.add(record)
    db.flush()

    body = {
        "jti": str(jti),
        "action_id": str(action.id),
        "issued_to_role": issued_to_role,
        "scope": "handoff:read",
        "exp": int(expires_at.timestamp()),
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    data_b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    token = f"{data_b64}.{_sign_b64(data_b64)}"
    return token, record


def verify_qr_signature(token: str) -> QRTokenPayload:
    parts = token.split(".")
    if len(parts) != 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed QR token format."
        )
    data_b64, sig = parts
    expected_sig = _sign_b64(data_b64)
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid QR token signature."
        )

    padded = data_b64 + "=" * (-len(data_b64) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Corrupt QR token payload."
        ) from exc

    if data.get("scope") != "handoff:read":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient QR token scope."
        )

    return QRTokenPayload(
        jti=str(data["jti"]),
        action_id=str(data["action_id"]),
        issued_to_role=str(data["issued_to_role"]),
        scope=str(data["scope"]),
        exp=int(data["exp"]),
    )


def redeem_qr_token(
    db: Session,
    *,
    token: str,
    actor_id: str,
    actor_role: str,
) -> tuple[QRTokenRecord, ActionProposal]:
    parsed = verify_qr_signature(token)
    now = datetime.now(timezone.utc)
    if int(now.timestamp()) > parsed.exp:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="QR handoff token has expired."
        )

    try:
        jti_uuid = uuid.UUID(parsed.jti)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid jti in QR token."
        ) from exc

    record = db.get(QRTokenRecord, jti_uuid)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="QR token record not found."
        )
    if record.revoked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="QR token has been revoked."
        )
    if record.redeemed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="QR token has already been redeemed."
        )
    if actor_role != record.issued_to_role and actor_role not in {
        "responder",
        "clinician_reviewer",
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Role '{actor_role}' cannot redeem QR issued for '{record.issued_to_role}'."
            ),
        )

    action = db.get(ActionProposal, record.action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Referenced action proposal not found."
        )

    record.redeemed_at = now
    record.redeemed_by = actor_id
    db.flush()
    return record, action


def revoke_qr_token(db: Session, *, jti: uuid.UUID) -> QRTokenRecord:
    record = db.get(QRTokenRecord, jti)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="QR token record not found."
        )
    record.revoked = True
    db.flush()
    return record
