import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.models.claim_source import ClaimSource
    from app.models.incident import Incident


class EvidenceAsset(TimestampMixin, Base):
    __tablename__ = "evidence_assets"
    __table_args__ = (
        Index("ix_evidence_incident_status", "incident_id", "processing_status"),
        Index("ix_evidence_sha256", "sha256"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    declared_mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    detected_mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )
    integrity_status: Mapped[str] = mapped_column(String(32), nullable=False, default="valid")
    scan_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="skipped_local_dev"
    )
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="uploaded")
    extracted_text_cache: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    media_duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    image_width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    incident: Mapped["Incident"] = relationship(back_populates="evidence_assets")
    claim_sources: Mapped[list["ClaimSource"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
