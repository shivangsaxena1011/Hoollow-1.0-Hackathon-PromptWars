from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.audit.chain import append_audit_event
from app.core.auth.rbac import ActorContext
from app.models.claim import Claim
from app.models.claim_source import ClaimSource
from app.models.evidence import EvidenceAsset
from app.models.incident import Incident
from app.services.eac_service import compile_action_proposal, verify_incident


def _add_asset_and_claim(
    db: Session,
    *,
    incident_id: uuid.UUID,
    filename: str,
    text_body: str,
    subject: str,
    predicate: str,
    value: dict[str, object],
    claim_type: str,
    claim_nature: str,
    event_time: datetime,
    confidence: float,
) -> Claim:
    raw = text_body.encode("utf-8")
    asset = EvidenceAsset(
        incident_id=incident_id,
        original_filename=filename,
        storage_key=f"synthetic/{incident_id}/{uuid.uuid4()}_{filename}",
        sha256=hashlib.sha256(raw).hexdigest(),
        declared_mime_type="text/plain",
        detected_mime_type="text/plain",
        byte_size=len(raw),
        captured_at=event_time,
        integrity_status="valid",
        scan_status="skipped_local_dev",
        processing_status="processed",
        extracted_text_cache={"text": text_body},
    )
    db.add(asset)
    db.flush()

    claim = Claim(
        incident_id=incident_id,
        subject=subject,
        predicate=predicate,
        value=value,
        claim_type=claim_type,
        claim_nature=claim_nature,
        provenance_status="verified_span",
        verification_status="unverified",
        model_confidence=confidence,
        extraction_model="synthetic_demo_seed",
        extraction_model_version="1.0",
        prompt_version="synthetic_v1",
        extraction_request_id=f"demo-{uuid.uuid4().hex[:8]}",
        extracted_at=event_time,
        event_time=event_time,
        observed_at=event_time,
    )
    db.add(claim)
    db.flush()

    db.add(
        ClaimSource(
            claim_id=claim.id,
            asset_id=asset.id,
            source_location={"type": "text", "char_start": 0, "char_end": len(text_body)},
            excerpt=text_body[:400],
            provenance_validation_status="verified_span",
        )
    )
    return claim


def seed_demo_scenario(
    db: Session,
    *,
    scenario: str,
    actor: ActorContext,
) -> Incident:
    now = datetime.now(timezone.utc)
    scenario_key = scenario.strip().lower()

    if scenario_key == "civic":
        incident = Incident(
            domain_id="civic",
            title="[SYNTHETIC DEMO] Sector 4 Main Water Pipeline Rupture",
            description=(
                "Synthetic demonstration: Citizen voice report (Hindi/English) + municipal "
                "inspection note. Demonstrates missing critical location gap, transient "
                "pressure update supersession, simulation, gap resolution, and QR handoff."
            ),
            status="open",
            is_synthetic_demo=True,
        )
        db.add(incident)
        db.flush()

        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="citizen_voice_transcript.txt",
            text_body=(
                "Paani ki main pipeline phat gayi hai near the market road. "
                "Heavy water flooding across two lanes."
            ),
            subject="infrastructure",
            predicate="issue_type",
            value={"text": "water_pipeline_rupture", "authority": "citizen"},
            claim_type="citizen_report",
            claim_nature="persistent",
            event_time=now - timedelta(hours=2),
            confidence=0.93,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="citizen_photo_caption.txt",
            text_body="Pressurized water jet undermining asphalt edge and pedestrian walkway.",
            subject="incident",
            predicate="description",
            value={
                "text": "Pressurized main pipeline rupture flooding two lanes and undermining curb",
                "authority": "citizen",
            },
            claim_type="visual_observation",
            claim_nature="persistent",
            event_time=now - timedelta(hours=1, minutes=45),
            confidence=0.91,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="telemetry_pressure_t1.txt",
            text_body="Line pressure reading at 14 PSI (low drop).",
            subject="water_pipeline",
            predicate="pressure_status",
            value={"text": "14 PSI drop", "authority": "sensor"},
            claim_type="sensor_reading",
            claim_nature="transient",
            event_time=now - timedelta(hours=1, minutes=30),
            confidence=0.96,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="telemetry_pressure_t2.txt",
            text_body="Updated line pressure reading: 4 PSI (critical loss).",
            subject="water_pipeline",
            predicate="pressure_status",
            value={"text": "4 PSI critical loss", "authority": "sensor"},
            claim_type="sensor_reading",
            claim_nature="transient",
            event_time=now - timedelta(minutes=20),
            confidence=0.98,
        )

    elif scenario_key == "disaster":
        incident = Incident(
            domain_id="disaster",
            title="[SYNTHETIC DEMO] Riverbend Flash Flood & Bridge Access Conflict",
            description=(
                "Synthetic demonstration: Contradictory bridge status reports, stale shelter "
                "telemetry (>6h TTL), and trapped-civilian safety trigger."
            ),
            status="open",
            is_synthetic_demo=True,
        )
        db.add(incident)
        db.flush()

        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="volunteer_dispatch_sms.txt",
            text_body="Flash flood at North Riverbend Bridge; 6 residents trapped on roof.",
            subject="disaster",
            predicate="incident_type",
            value={"text": "flash_flood_trapped_civilians", "authority": "responder"},
            claim_type="field_report",
            claim_nature="persistent",
            event_time=now - timedelta(hours=1),
            confidence=0.95,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="location_pin.txt",
            text_body="North Riverbend Bridge, Milepost 14.",
            subject="incident",
            predicate="located_at",
            value={"text": "North Riverbend Bridge, Milepost 14", "authority": "responder"},
            claim_type="geolocation",
            claim_nature="persistent",
            event_time=now - timedelta(hours=1),
            confidence=0.97,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="early_route_report.txt",
            text_body="North Riverbend Bridge lane 1 is passable for high-clearance trucks.",
            subject="blocked_route",
            predicate="status",
            value={"text": "passable_high_clearance", "authority": "citizen"},
            claim_type="field_report",
            claim_nature="persistent",
            event_time=now - timedelta(minutes=50),
            confidence=0.72,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="drone_recon_note.txt",
            text_body="North Riverbend Bridge approach washed out and impassable.",
            subject="blocked_route",
            predicate="status",
            value={"text": "washed_out_impassable", "authority": "responder"},
            claim_type="recon_observation",
            claim_nature="persistent",
            event_time=now - timedelta(minutes=30),
            confidence=0.96,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="shelter_capacity_old.txt",
            text_body="East Hall Shelter has 40 beds open.",
            subject="shelter",
            predicate="capacity",
            value={"text": "40_beds_open", "authority": "official"},
            claim_type="shelter_status",
            claim_nature="transient",
            event_time=now - timedelta(hours=9),
            confidence=0.88,
        )

    elif scenario_key == "healthcare":
        incident = Incident(
            domain_id="healthcare",
            title="[SYNTHETIC DEMO] Emergency Triage: Penicillin Allergy & Amoxicillin Rx",
            description=(
                "Synthetic demonstration: Mixed-language family speech + scanned prescription "
                "showing Penicillin allergy alongside Amoxicillin 500mg prescription. "
                "Triggers RULE-SAFE-01 clinical safety review without diagnosing."
            ),
            status="open",
            is_synthetic_demo=True,
        )
        db.add(incident)
        db.flush()

        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="family_voice_note.txt",
            text_body=(
                "Patient has high fever and sore throat since yesterday; allergic to Penicillin."
            ),
            subject="patient_report",
            predicate="handoff_context",
            value={
                "text": "Acute febrile sore throat; family reports prior Penicillin reaction",
                "authority": "citizen",
            },
            claim_type="patient_history",
            claim_nature="persistent",
            event_time=now - timedelta(minutes=45),
            confidence=0.92,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="old_clinic_card.txt",
            text_body="Documented Allergy: Penicillin (severe urticaria).",
            subject="allergy",
            predicate="status",
            value={"text": "Penicillin (severe urticaria)", "authority": "clinician"},
            claim_type="clinical_record",
            claim_nature="persistent",
            event_time=now - timedelta(days=30),
            confidence=0.98,
        )
        _add_asset_and_claim(
            db,
            incident_id=incident.id,
            filename="urgent_care_rx.txt",
            text_body="Prescribed: Amoxicillin 500mg TID x 7 days.",
            subject="medication",
            predicate="prescribed",
            value={"text": "Amoxicillin 500mg TID", "authority": "clinician"},
            claim_type="prescription",
            claim_nature="persistent",
            event_time=now - timedelta(minutes=30),
            confidence=0.95,
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown demo scenario '{scenario}'. Use civic, disaster, or healthcare.",
        )

    append_audit_event(
        db,
        incident_id=incident.id,
        event_type="synthetic_demo_seeded",
        actor_id=actor.actor_id,
        payload={"scenario": scenario_key, "is_synthetic_demo": True},
    )
    db.commit()

    verify_incident(db, incident_id=incident.id, actor=actor)
    compile_action_proposal(db, incident_id=incident.id, actor=actor)
    db.refresh(incident)
    return incident
