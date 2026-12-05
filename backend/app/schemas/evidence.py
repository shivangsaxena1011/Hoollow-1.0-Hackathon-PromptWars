from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EvidenceAssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    original_filename: str
    storage_key: str
    sha256: str
    declared_mime_type: str
    detected_mime_type: str
    byte_size: int
    captured_at: datetime | None
    uploaded_at: datetime
    integrity_status: str
    scan_status: str
    processing_status: str
    extracted_text_cache: dict[str, Any] | None
    media_duration_sec: float | None
    image_width: int | None
    image_height: int | None
    page_count: int | None
    created_at: datetime
