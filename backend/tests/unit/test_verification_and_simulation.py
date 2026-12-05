from datetime import datetime, timedelta, timezone

from app.adapters.registry import get_adapter
from app.core.simulation.simulator import HypotheticalAssumption, run_counterfactual_simulation
from app.core.verification.engine import (
    AssetSnapshot,
    ClaimSnapshot,
    DuplicateCandidate,
    evaluate_incident,
)


def _now() -> datetime:
    return datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


def _claim(
    cid: str,
    subject: str,
    predicate: str,
    value: object,
    *,
    nature: str = "persistent",
    provenance: str = "verified_span",
    event_time: datetime | None = None,
    authority_rank: int = 1,
) -> ClaimSnapshot:
    ts = event_time or _now()
    return ClaimSnapshot(
        id=cid,
        subject=subject,
        predicate=predicate,
        value=value,
        claim_type="test",
        claim_nature=nature,
        provenance_status=provenance,
        verification_status="unverified",
        extracted_at=ts,
        event_time=ts,
        observed_at=ts,
        authority_rank=authority_rank,
    )


def _good_asset() -> AssetSnapshot:
    return AssetSnapshot(
        id="asset-1",
        original_filename="report.txt",
        integrity_status="valid",
        scan_status="skipped_local_dev",
        processing_status="processed",
    )


def test_civic_normal_case_passes_gate() -> None:
    adapter = get_adapter("civic")
    claims = [
        _claim("c1", "infrastructure", "issue_type", {"text": "water_pipeline_rupture"}),
        _claim("c2", "incident", "located_at", {"text": "Sector 4 Main Road"}),
        _claim("c3", "incident", "description", {"text": "Flooding across two lanes"}),
    ]
    res = evaluate_incident(
        adapter=adapter,
        assets=[_good_asset()],
        claims=claims,
        reference_time=_now(),
    )
    assert res.gate_status == "ready_for_approval"
    assert res.blocking_reasons == []


def test_invalid_provenance_and_corrupted_asset_block_gate() -> None:
    adapter = get_adapter("civic")
    bad_asset = AssetSnapshot(
        id="asset-bad",
        original_filename="bad.pdf",
        integrity_status="corrupted",
        scan_status="skipped_local_dev",
        processing_status="quarantined",
    )
    claims = [
        _claim(
            "c1",
            "infrastructure",
            "issue_type",
            {"text": "pothole"},
            provenance="provenance_unresolved",
        ),
        _claim("c2", "incident", "located_at", {"text": "Main St"}),
    ]
    res = evaluate_incident(
        adapter=adapter,
        assets=[bad_asset],
        claims=claims,
        reference_time=_now(),
    )
    assert res.gate_status == "blocked"
    prov = next(v for v in res.verifications if v.rule_id == "RULE-PROV-01")
    assert prov.status == "blocked"
    assert res.claim_statuses["c1"] == "unverified"


def test_contradictory_claims_are_both_preserved() -> None:
    adapter = get_adapter("disaster")
    claims = [
        _claim("c1", "disaster", "incident_type", {"text": "flash_flood"}),
        _claim("c2", "incident", "located_at", {"text": "Riverbend Bridge"}),
        _claim("c3", "disaster", "event_time", {"text": "2026-12-06T10:00Z"}),
        _claim("c4", "blocked_route", "status", {"text": "passable"}),
        _claim("c5", "blocked_route", "status", {"text": "washed_out_impassable"}),
    ]
    res = evaluate_incident(
        adapter=adapter,
        assets=[_good_asset()],
        claims=claims,
        reference_time=_now(),
    )
    assert res.gate_status == "blocked"
    assert res.claim_statuses["c4"] == "conflicted"
    assert res.claim_statuses["c5"] == "conflicted"
    assert any(r.relation_type == "contradicts" for r in res.relations)


def test_temporal_supersession_transient_vs_persistent_and_stale() -> None:
    adapter = get_adapter("disaster")
    t_old = _now() - timedelta(hours=8)  # exceeds 6h TTL for disaster transient
    t_new = _now() - timedelta(minutes=15)
    claims = [
        _claim("c1", "disaster", "incident_type", {"text": "flood"}),
        _claim("c2", "incident", "located_at", {"text": "North Ward"}),
        _claim("c3", "disaster", "event_time", {"text": "2026-12-06T11:45Z"}),
        _claim(
            "c_old", "water_level", "depth", {"text": "1ft"}, nature="transient", event_time=t_old
        ),
        _claim(
            "c_new",
            "water_level",
            "depth",
            {"text": "4ft"},
            nature="transient",
            event_time=t_new,
            authority_rank=2,
        ),
        _claim(
            "c_stale", "shelter", "capacity", {"text": "20"}, nature="transient", event_time=t_old
        ),
    ]
    res = evaluate_incident(
        adapter=adapter,
        assets=[_good_asset()],
        claims=claims,
        reference_time=_now(),
    )
    assert res.claim_statuses["c_old"] == "superseded"
    assert res.claim_statuses["c_new"] == "verified"
    assert res.claim_statuses["c_stale"] == "stale"


def test_healthcare_penicillin_amoxicillin_safety_trigger() -> None:
    adapter = get_adapter("healthcare")
    claims = [
        _claim("c1", "patient_report", "handoff_context", {"text": "Acute fever"}),
        _claim("c2", "allergy", "status", {"text": "Penicillin"}),
        _claim("c3", "medication", "prescribed", {"text": "Amoxicillin 500mg"}),
    ]
    res = evaluate_incident(
        adapter=adapter,
        assets=[_good_asset()],
        claims=claims,
        reference_time=_now(),
    )
    assert res.gate_status == "blocked"
    safe = [v for v in res.verifications if v.rule_id == "RULE-SAFE-01"]
    assert safe and safe[0].status == "safety_concern"


def test_duplicate_candidate_emits_warning() -> None:
    adapter = get_adapter("civic")
    claims = [
        _claim("c1", "infrastructure", "issue_type", {"text": "road_sinkhole"}),
        _claim("c2", "incident", "located_at", {"text": "Ward 3"}),
    ]
    res = evaluate_incident(
        adapter=adapter,
        assets=[_good_asset()],
        claims=claims,
        duplicate_candidates=[
            DuplicateCandidate(
                incident_id="inc-other",
                title="Ward 3 sinkhole",
                domain_id="civic",
                similarity_reason="Shared keywords: ward, sinkhole",
            )
        ],
        reference_time=_now(),
    )
    dup = next(v for v in res.verifications if v.rule_id == "RULE-DUP-01")
    assert dup.status == "warning"


def test_counterfactual_simulation_does_not_mutate_input_claims() -> None:
    adapter = get_adapter("civic")
    original_claims = [
        _claim("c1", "infrastructure", "issue_type", {"text": "water_pipeline_rupture"}),
    ]
    sim = run_counterfactual_simulation(
        adapter=adapter,
        assets=[_good_asset()],
        claims=original_claims,
        assumptions=[
            HypotheticalAssumption(
                assumption_id="a1",
                assumption_type="assume_gap_filled",
                subject="incident",
                predicate="located_at",
                value={"text": "Sector 4 Main Road"},
                rationale="Simulate location filled",
            )
        ],
    )
    assert len(original_claims) == 1
    assert sim.action_eligibility_delta["before_gate_status"] == "blocked"
    assert sim.action_eligibility_delta["after_gate_status"] == "ready_for_approval"
    assert sim.action_eligibility_delta["gate_changed"] is True
