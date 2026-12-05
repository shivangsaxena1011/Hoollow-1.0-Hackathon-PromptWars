import io
from dataclasses import dataclass
from typing import Any

from mutagen import File as MutagenFile
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.ingestion.validator import UploadValidationError

MAX_EXTRACTED_TEXT_CHARS = 500_000  # Decompression / text-explosion cap


@dataclass(frozen=True)
class ExtractedAssetMetadata:
    extracted_text_cache: dict[str, Any] | None = None
    media_duration_sec: float | None = None
    image_width: int | None = None
    image_height: int | None = None
    page_count: int | None = None


def extract_asset_metadata(
    *,
    data: bytes,
    detected_mime_type: str,
    max_pdf_pages: int = 50,
) -> ExtractedAssetMetadata:
    if detected_mime_type in {"image/jpeg", "image/png"}:
        try:
            with Image.open(io.BytesIO(data)) as img:
                img.verify()
            with Image.open(io.BytesIO(data)) as img:
                width, height = img.size
            if width <= 0 or height <= 0:
                raise UploadValidationError("Invalid image dimensions")
            return ExtractedAssetMetadata(image_width=width, image_height=height)
        except (UnidentifiedImageError, OSError) as exc:
            raise UploadValidationError(f"Corrupted image file: {exc}") from exc

    if detected_mime_type == "application/pdf":
        try:
            reader = PdfReader(io.BytesIO(data), strict=False)
            page_count = len(reader.pages)
            if page_count == 0:
                raise UploadValidationError("PDF has zero pages")
            if page_count > max_pdf_pages:
                raise UploadValidationError(
                    f"PDF page count {page_count} exceeds limit of {max_pdf_pages}"
                )
            pages_text: dict[str, str] = {}
            total_chars = 0
            for idx, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                total_chars += len(page_text)
                if total_chars > MAX_EXTRACTED_TEXT_CHARS:
                    raise UploadValidationError(
                        "PDF extracted text exceeds decompression safety cap"
                    )
                pages_text[str(idx)] = page_text
            return ExtractedAssetMetadata(
                page_count=page_count,
                extracted_text_cache={"pages": pages_text},
            )
        except UploadValidationError:
            raise
        except (PdfReadError, Exception) as exc:
            raise UploadValidationError(f"Corrupted or unreadable PDF: {exc}") from exc

    if detected_mime_type.startswith(("audio/", "video/")):
        try:
            audio = MutagenFile(io.BytesIO(data))
            if audio is None or audio.info is None:
                raise UploadValidationError("Unable to parse audio stream metadata")
            duration = float(getattr(audio.info, "length", 0.0) or 0.0)
            if duration <= 0.0:
                raise UploadValidationError("Audio duration must be positive")
            return ExtractedAssetMetadata(media_duration_sec=round(duration, 3))
        except UploadValidationError:
            raise
        except Exception as exc:
            raise UploadValidationError(f"Corrupted audio file: {exc}") from exc

    if detected_mime_type == "text/plain":
        text = data.decode("utf-8")
        if len(text) > MAX_EXTRACTED_TEXT_CHARS:
            raise UploadValidationError("Text file exceeds character safety limit")
        return ExtractedAssetMetadata(extracted_text_cache={"text": text})

    raise UploadValidationError(
        f"Unsupported MIME type for metadata extraction: {detected_mime_type}"
    )
