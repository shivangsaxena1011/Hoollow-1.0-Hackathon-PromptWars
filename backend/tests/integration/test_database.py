from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect

from app.models.claim import Claim
from app.models.claim_source import ClaimSource
from app.models.evidence import EvidenceAsset
from app.models.incident import Incident


@pytest.mark.integration
def test_database_tables_and_relationships(db_session):
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert {"incidents", "evidence_assets", "claims", "claim_sources"}.issubset(tables)

    incident = Incident(
        domain_id="civic",
        title="Synthetic Civic Pipeline Report",
        description="Integration test incident",
        status="open",
        is_synthetic_demo=True,
    )
    db_session.add(incident)
    db_session.flush()

    asset = EvidenceAsset(
        incident_id=incident.id,
        original_filename="report.txt",
        storage_key="test-key-001.txt",
        sha256="a" * 64,
        declared_mime_type="text/plain",
        detected_mime_type="text/plain",
        byte_size=32,
        integrity_status="valid",
        scan_status="skipped_local_dev",
        processing_status="validated",
        extracted_text_cache={"text": "Pipeline leaking at Gate 4"},
    )
    db_session.add(asset)
    db_session.flush()

    claim = Claim(
        incident_id=incident.id,
        subject="water_pipeline",
        predicate="reported_as",
        value="leaking",
        claim_type="reported",
        claim_nature="transient",
        provenance_status="resolved",
        verification_status="unverified",
        model_confidence=0.9,
        extraction_model="models/gemini-4-hydrogen",
        extraction_model_version="gemini-4-hydrogen",
        prompt_version="eac-extract-v1.0",
        extraction_request_id="ext-test-001",
        extracted_at=datetime.now(timezone.utc),
    )
    db_session.add(claim)
    db_session.flush()

    source = ClaimSource(
        claim_id=claim.id,
        asset_id=asset.id,
        source_location={"type": "text", "char_start": 0, "char_end": 16},
        excerpt="Pipeline leaking",
        provenance_validation_status="resolved",
    )
    db_session.add(source)
    db_session.flush()

    assert len(incident.claims) == 1
    assert len(incident.evidence_assets) == 1
    assert claim.sources[0].asset_id == asset.id
