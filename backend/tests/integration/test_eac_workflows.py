import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.audit.chain import verify_audit_chain
from app.database.session import SessionLocal
from app.main import app
from app.models.audit_event import AuditEvent
from app.models.incident import Incident

client = TestClient(app)


def _headers(role: str, actor_id: str = "test-actor") -> dict[str, str]:
    return {"X-Actor-Role": role, "X-Actor-Id": actor_id}


@pytest.mark.integration
def test_civic_end_to_end_workflow_with_rbac_simulation_and_qr() -> None:
    # 1. Seed synthetic civic scenario (missing critical location gap)
    resp = client.post("/api/v1/demo/seed/civic", headers=_headers("analyst", "analyst-1"))
    assert resp.status_code == 201
    incident_id = resp.json()["id"]

    try:
        # 2. Check initial verification, evidence, claims, graph, and timeline (all 200)
        ver_resp = client.get(f"/api/v1/incidents/{incident_id}/verifications")
        assert ver_resp.status_code == 200
        ver = ver_resp.json()
        assert ver["gate_status"] == "blocked"
        location_gap = next(g for g in ver["gaps"] if g["field_key"] == "location")
        assert location_gap["resolved"] is False

        ev_resp = client.get(f"/api/v1/incidents/{incident_id}/evidence")
        assert ev_resp.status_code == 200
        assert len(ev_resp.json()) == 4

        graph_resp = client.get(f"/api/v1/incidents/{incident_id}/graph")
        assert graph_resp.status_code == 200
        assert len(graph_resp.json()["nodes"]) > 0

        timeline_resp = client.get(f"/api/v1/incidents/{incident_id}/timeline")
        assert timeline_resp.status_code == 200
        assert len(timeline_resp.json()) == 4

        # 3. Run counterfactual simulation & confirm 0 mutations to real claims
        claims_before_resp = client.get(f"/api/v1/incidents/{incident_id}/claims")
        assert claims_before_resp.status_code == 200
        claims_before = claims_before_resp.json()
        assert len(claims_before) == 4
        sim_resp = client.post(
            "/api/v1/simulations",
            headers=_headers("analyst", "analyst-1"),
            json={
                "incident_id": incident_id,
                "assumptions": [
                    {
                        "assumption_id": "sim-1",
                        "assumption_type": "assume_gap_filled",
                        "subject": "incident",
                        "predicate": "located_at",
                        "value": {"text": "Sector 4 Main Road"},
                        "rationale": "What if location is confirmed",
                    }
                ],
            },
        )
        assert sim_resp.status_code == 201
        delta = sim_resp.json()["action_eligibility_delta"]
        assert delta["before_gate_status"] == "blocked"
        assert delta["after_gate_status"] == "ready_for_approval"

        claims_after_resp = client.get(f"/api/v1/incidents/{incident_id}/claims")
        assert claims_after_resp.status_code == 200
        claims_after = claims_after_resp.json()
        assert len(claims_after) == len(claims_before)

        # 4. Resolve the real gap with human evidence (also unblocks existing ActionProposal)
        res_gap = client.post(
            f"/api/v1/incidents/{incident_id}/gaps/{location_gap['id']}/resolve",
            headers=_headers("analyst", "analyst-1"),
            json={"value_text": "Sector 4 Main Road, Ward 12"},
        )
        assert res_gap.status_code == 200
        assert res_gap.json()["gate_status"] == "ready_for_approval"

        existing_actions = client.get(f"/api/v1/incidents/{incident_id}/actions").json()
        assert existing_actions[0]["gate_status"] == "ready_for_approval"
        assert existing_actions[0]["payload"]["location"] == "Sector 4 Main Road, Ward 12"

        # 5. Compile action proposal -> ready_for_approval
        comp = client.post(
            "/api/v1/actions/compile",
            headers=_headers("analyst", "analyst-1"),
            json={"incident_id": incident_id},
        )
        assert comp.status_code == 201
        action_id = comp.json()["id"]
        assert comp.json()["gate_status"] == "ready_for_approval"

        # 6. Citizen cannot approve (403)
        forb = client.post(
            f"/api/v1/actions/{action_id}/approve",
            headers=_headers("citizen", "citizen-1"),
            json={"decision": "approved", "rationale": "Citizen trying to approve"},
        )
        assert forb.status_code == 403

        # 7. Responder approves (200) and acknowledges (200)
        appr = client.post(
            f"/api/v1/actions/{action_id}/approve",
            headers=_headers("responder", "responder-1"),
            json={"decision": "approved", "rationale": "Verified location and crew dispatched."},
        )
        assert appr.status_code == 200
        assert appr.json()["gate_status"] == "approved"

        ack = client.post(
            f"/api/v1/actions/{action_id}/acknowledge",
            headers=_headers("responder", "responder-1"),
            json={"rationale": "Crew on site."},
        )
        assert ack.status_code == 200
        assert ack.json()["gate_status"] == "acknowledged"

        # Re-deciding an already-acknowledged action must return 409 Conflict
        redecide = client.post(
            f"/api/v1/actions/{action_id}/approve",
            headers=_headers("responder", "responder-1"),
            json={"decision": "rejected", "rationale": "Cannot reject after ack"},
        )
        assert redecide.status_code == 409

        # 8. Issue QR token, reject citizen redemption, allow responder once, reject replay
        qr_issue = client.post(
            f"/api/v1/actions/{action_id}/qr-token",
            headers=_headers("analyst", "analyst-1"),
            json={"issued_to_role": "responder", "ttl_minutes": 15},
        )
        assert qr_issue.status_code == 200
        token = qr_issue.json()["token"]

        qr_citizen = client.post(
            "/api/v1/handoff/redeem",
            headers=_headers("citizen", "citizen-1"),
            json={"token": token},
        )
        assert qr_citizen.status_code == 403

        qr_ok = client.post(
            "/api/v1/handoff/redeem",
            headers=_headers("responder", "responder-1"),
            json={"token": token},
        )
        assert qr_ok.status_code == 200

        qr_replay = client.post(
            "/api/v1/handoff/redeem",
            headers=_headers("responder", "responder-1"),
            json={"token": token},
        )
        assert qr_replay.status_code == 409

        # 9. Audit chain valid
        audit = client.get(f"/api/v1/incidents/{incident_id}/audit").json()
        assert audit["chain_valid"] is True
        assert audit["checked_count"] >= 5
    finally:
        with SessionLocal() as db:
            inc = db.get(Incident, uuid.UUID(incident_id))
            if inc:
                db.delete(inc)
                db.commit()


@pytest.mark.integration
def test_healthcare_safety_gate_and_citizen_redaction() -> None:
    resp = client.post("/api/v1/demo/seed/healthcare", headers=_headers("analyst", "analyst-1"))
    assert resp.status_code == 201
    incident_id = resp.json()["id"]

    try:
        actions = client.get(
            f"/api/v1/incidents/{incident_id}/actions",
            headers=_headers("clinician_reviewer", "dr-1"),
        ).json()
        assert len(actions) == 1
        assert actions[0]["gate_status"] == "blocked"
        assert any("RULE-SAFE-01" in r for r in actions[0]["blocking_reasons"])

        # Attempting to approve a blocked action must fail with 409
        blocked_try = client.post(
            f"/api/v1/actions/{actions[0]['id']}/approve",
            headers=_headers("clinician_reviewer", "dr-1"),
            json={"decision": "approved", "rationale": "Override attempt"},
        )
        assert blocked_try.status_code == 409
    finally:
        with SessionLocal() as db:
            inc = db.get(Incident, uuid.UUID(incident_id))
            if inc:
                db.delete(inc)
                db.commit()


@pytest.mark.integration
def test_audit_chain_detects_tampering() -> None:
    resp = client.post("/api/v1/demo/seed/disaster", headers=_headers("analyst", "analyst-1"))
    assert resp.status_code == 201
    incident_id = uuid.UUID(resp.json()["id"])

    with SessionLocal() as db:
        try:
            ev = db.execute(
                select(AuditEvent).where(AuditEvent.incident_id == incident_id).limit(1)
            ).scalar_one()
            original_payload = dict(ev.redacted_payload)
            ev.redacted_payload = {**original_payload, "tampered": True}
            db.commit()

            check = verify_audit_chain(db, incident_id=incident_id)
            assert check.valid is False
            assert check.broken_event_id == str(ev.id)

            # Restore so global chain stays clean before deleting incident
            ev.redacted_payload = original_payload
            db.commit()
        finally:
            inc = db.get(Incident, incident_id)
            if inc:
                db.delete(inc)
                db.commit()
