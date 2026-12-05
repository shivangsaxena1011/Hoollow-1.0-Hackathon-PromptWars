import hashlib
import io

import pytest
from PIL import Image
from pypdf import PdfWriter

from app.core.ingestion.metadata import extract_asset_metadata
from app.core.ingestion.validator import UploadValidationError, validate_upload_bytes


def make_valid_png_bytes(width: int = 120, height: int = 80) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(20, 80, 160))
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_pdf_bytes(num_pages: int = 1) -> bytes:
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_valid_png_upload_accepted_and_sha256_verified():
    data = make_valid_png_bytes()
    info = validate_upload_bytes(
        raw_filename="pipeline_photo.png",
        declared_mime_type="image/png",
        data=data,
        max_file_size_bytes=25 * 1024 * 1024,
    )
    assert info.sanitized_filename == "pipeline_photo.png"
    assert info.detected_mime_type == "image/png"
    assert info.sha256 == hashlib.sha256(data).hexdigest()
    assert info.byte_size == len(data)


def test_invalid_magic_bytes_rejected():
    with pytest.raises(UploadValidationError, match="magic bytes|signature"):
        validate_upload_bytes(
            raw_filename="fake.png",
            declared_mime_type="image/png",
            data=b"NOT_A_REAL_PNG_FILE",
            max_file_size_bytes=1024 * 1024,
        )


def test_executable_signature_rejected():
    with pytest.raises(UploadValidationError, match="Executable"):
        validate_upload_bytes(
            raw_filename="payload.txt",
            declared_mime_type="text/plain",
            data=b"MZ\x90\x00\x03\x00",
            max_file_size_bytes=1024 * 1024,
        )


def test_mime_mismatch_rejected():
    data = make_valid_png_bytes()
    with pytest.raises(UploadValidationError, match="Declared MIME"):
        validate_upload_bytes(
            raw_filename="photo.png",
            declared_mime_type="application/pdf",
            data=data,
            max_file_size_bytes=1024 * 1024,
        )


def test_oversized_file_rejected():
    data = b"a" * 1025
    with pytest.raises(UploadValidationError, match="exceeds limit"):
        validate_upload_bytes(
            raw_filename="note.txt",
            declared_mime_type="text/plain",
            data=data,
            max_file_size_bytes=1024,
        )


def test_empty_file_rejected():
    with pytest.raises(UploadValidationError, match="Empty file"):
        validate_upload_bytes(
            raw_filename="empty.txt",
            declared_mime_type="text/plain",
            data=b"",
            max_file_size_bytes=1024,
        )


def test_path_traversal_filename_rejected():
    data = b"safe text"
    with pytest.raises(UploadValidationError, match="Path traversal"):
        validate_upload_bytes(
            raw_filename="../../etc/passwd.txt",
            declared_mime_type="text/plain",
            data=data,
            max_file_size_bytes=1024,
        )


def test_unsupported_extension_rejected():
    with pytest.raises(UploadValidationError, match="Unsupported file extension"):
        validate_upload_bytes(
            raw_filename="archive.zip",
            declared_mime_type="application/zip",
            data=b"PK\x03\x04",
            max_file_size_bytes=1024,
        )


def test_corrupted_pdf_and_page_limit_rejected():
    with pytest.raises(UploadValidationError, match="Corrupted"):
        extract_asset_metadata(
            data=b"%PDF-1.7\ncorrupt_body",
            detected_mime_type="application/pdf",
            max_pdf_pages=50,
        )

    over_limit_pdf = make_pdf_bytes(num_pages=51)
    with pytest.raises(UploadValidationError, match="exceeds limit"):
        extract_asset_metadata(
            data=over_limit_pdf,
            detected_mime_type="application/pdf",
            max_pdf_pages=50,
        )
