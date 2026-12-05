from app.core.provenance.validator import validate_span_against_asset
from app.schemas.claim import ProvenanceStatus
from app.schemas.provenance import AudioSpan, ImageSpan, PdfSpan, TextSpan


def test_valid_audio_span_accepted():
    res = validate_span_against_asset(
        span=AudioSpan(type="audio", start_seconds=1.2, end_seconds=4.5),
        media_duration_sec=10.0,
    )
    assert res.status == ProvenanceStatus.RESOLVED


def test_audio_end_beyond_duration_unresolved():
    res = validate_span_against_asset(
        span=AudioSpan(type="audio", start_seconds=1.0, end_seconds=12.5),
        media_duration_sec=10.0,
    )
    assert res.status == ProvenanceStatus.PROVENANCE_UNRESOLVED
    assert "exceeds" in (res.reason or "")


def test_valid_image_bbox_accepted():
    res = validate_span_against_asset(
        span=ImageSpan(type="image", bbox=(10, 20, 200, 150), coordinate_space="pixels"),
        image_width=640,
        image_height=480,
    )
    assert res.status == ProvenanceStatus.RESOLVED


def test_out_of_bounds_image_coordinates_unresolved():
    res = validate_span_against_asset(
        span=ImageSpan(type="image", bbox=(10, 20, 900, 150), coordinate_space="pixels"),
        image_width=640,
        image_height=480,
    )
    assert res.status == ProvenanceStatus.PROVENANCE_UNRESOLVED


def test_valid_pdf_span_resolves_excerpt():
    res = validate_span_against_asset(
        span=PdfSpan(type="pdf", page=1, char_start=0, char_end=14),
        page_count=2,
        extracted_text_cache={"pages": {"1": "Water leakage reported near Gate 4", "2": "End"}},
    )
    assert res.status == ProvenanceStatus.RESOLVED
    assert res.verified_excerpt == "Water leakage "


def test_invalid_pdf_page_unresolved():
    res = validate_span_against_asset(
        span=PdfSpan(type="pdf", page=3, char_start=0, char_end=5),
        page_count=2,
        extracted_text_cache={"pages": {"1": "abc", "2": "def"}},
    )
    assert res.status == ProvenanceStatus.PROVENANCE_UNRESOLVED


def test_invalid_text_offset_unresolved():
    res = validate_span_against_asset(
        span=TextSpan(type="text", char_start=0, char_end=100),
        extracted_text_cache={"text": "Short text"},
    )
    assert res.status == ProvenanceStatus.PROVENANCE_UNRESOLVED
