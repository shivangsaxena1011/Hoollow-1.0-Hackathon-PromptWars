import io
import math
import struct
import wave

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader

from app.config import get_settings
from app.integrations.gemini.extraction import (
    ExtractionExecutionResult,
    extract_from_evidence_bytes,
)


def _require_live_gemini_settings():
    settings = get_settings()
    if not settings.gemini_configured:
        pytest.fail("GEMINI_API_KEY is not set; cannot run live Gemini integration tests")
    return settings


def _make_synthetic_image() -> bytes:
    img = Image.new("RGB", (400, 200), color=(240, 244, 248))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 380, 180], outline=(180, 30, 30), width=4)
    draw.text((40, 80), "WATER PIPE LEAK - SECTOR 4", fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_synthetic_wav(duration_sec: float = 1.5, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    num_samples = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            val = int(8000 * math.sin(2 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _make_synthetic_pdf_with_text(text: str) -> bytes:
    # Minimal valid 1-page PDF with Helvetica text stream
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 40 720 Td ({safe_text}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1")
            + stream
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)


@pytest.mark.integration
def test_gemini_text_extraction_live():
    settings = _require_live_gemini_settings()
    text = "Citizen report: Main water pipeline burst near Sector 4 Gate at 08:30 AM."
    result = extract_from_evidence_bytes(
        settings=settings,
        asset_id="fixture-text-001",
        domain_id="civic",
        mime_type="text/plain",
        data=text.encode("utf-8"),
        extracted_text_cache={"text": text},
    )
    assert isinstance(result, ExtractionExecutionResult)
    assert result.payload.reconstructed_intent
    assert len(result.payload.claims) >= 1


@pytest.mark.integration
def test_gemini_image_extraction_live():
    settings = _require_live_gemini_settings()
    img_bytes = _make_synthetic_image()
    result = extract_from_evidence_bytes(
        settings=settings,
        asset_id="fixture-img-001",
        domain_id="civic",
        mime_type="image/png",
        data=img_bytes,
    )
    assert isinstance(result, ExtractionExecutionResult)
    assert result.payload.reconstructed_intent


@pytest.mark.integration
def test_gemini_audio_extraction_live():
    settings = _require_live_gemini_settings()
    wav_bytes = _make_synthetic_wav()
    result = extract_from_evidence_bytes(
        settings=settings,
        asset_id="fixture-audio-001",
        domain_id="civic",
        mime_type="audio/wav",
        data=wav_bytes,
    )
    assert isinstance(result, ExtractionExecutionResult)
    assert result.payload.reconstructed_intent


@pytest.mark.integration
def test_gemini_pdf_extraction_live():
    settings = _require_live_gemini_settings()
    pdf_bytes = _make_synthetic_pdf_with_text(
        "Municipal Notice: Water pipeline repair pending at Sector 4."
    )
    reader = PdfReader(io.BytesIO(pdf_bytes))
    page_text = reader.pages[0].extract_text() or ""
    result = extract_from_evidence_bytes(
        settings=settings,
        asset_id="fixture-pdf-001",
        domain_id="civic",
        mime_type="application/pdf",
        data=pdf_bytes,
        extracted_text_cache={"pages": {"1": page_text}},
    )
    assert isinstance(result, ExtractionExecutionResult)
    assert result.payload.reconstructed_intent
    assert len(result.payload.claims) >= 1
