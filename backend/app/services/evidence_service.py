from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.ingestion.metadata import extract_asset_metadata
from app.core.ingestion.scanner import LocalDevScannerService, ScannerService
from app.core.ingestion.validator import UploadValidationError, validate_upload_bytes
from app.core.storage.local import LocalEvidenceStorage
from app.models.evidence import EvidenceAsset
from app.models.incident import Incident


class EvidenceIngestionError(ValueError):
    """Raised when evidence ingestion fails."""


def ingest_evidence_file(
    *,
    db: Session,
    settings: Settings,
    incident_id: UUID,
    raw_filename: str,
    declared_mime_type: str,
    data: bytes,
    captured_at: datetime | None = None,
    scanner: ScannerService | None = None,
) -> EvidenceAsset:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise EvidenceIngestionError(f"Incident {incident_id} not found")

    current_bytes = db.scalar(
        select(func.coalesce(func.sum(EvidenceAsset.byte_size), 0)).where(
            EvidenceAsset.incident_id == incident_id
        )
    ) or 0

    try:
        validated = validate_upload_bytes(
            raw_filename=raw_filename,
            declared_mime_type=declared_mime_type,
            data=data,
            max_file_size_bytes=settings.max_file_size_bytes,
            current_incident_bytes=int(current_bytes),
            max_incident_size_bytes=settings.max_incident_size_bytes,
        )
    except UploadValidationError as exc:
        raise EvidenceIngestionError(str(exc)) from exc

    storage = LocalEvidenceStorage(settings.storage_root)
    storage_key = storage.generate_storage_key(validated.extension)
    quarantine_path = storage.write_quarantine(storage_key, data)

    active_scanner = scanner or LocalDevScannerService()
    scan_result = active_scanner.scan_file(quarantine_path)
    if scan_result.status in {"infected", "scan_error"}:
        storage.delete_quarantine(storage_key)
        raise EvidenceIngestionError(f"Upload blocked by scanner: {scan_result.detail}")

    try:
        meta = extract_asset_metadata(
            data=data,
            detected_mime_type=validated.detected_mime_type,
            max_pdf_pages=settings.max_pdf_pages,
        )
    except UploadValidationError as exc:
        storage.delete_quarantine(storage_key)
        raise EvidenceIngestionError(str(exc)) from exc

    storage.promote_to_validated(storage_key)

    asset = EvidenceAsset(
        incident_id=incident_id,
        original_filename=validated.sanitized_filename,
        storage_key=storage_key,
        sha256=validated.sha256,
        declared_mime_type=validated.declared_mime_type,
        detected_mime_type=validated.detected_mime_type,
        byte_size=validated.byte_size,
        captured_at=captured_at,
        uploaded_at=datetime.now(timezone.utc),
        integrity_status="valid",
        scan_status=scan_result.status,
        processing_status="validated",
        extracted_text_cache=meta.extracted_text_cache,
        media_duration_sec=meta.media_duration_sec,
        image_width=meta.image_width,
        image_height=meta.image_height,
        page_count=meta.page_count,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset
