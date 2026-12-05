import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.claim import Claim
    from app.models.evidence import EvidenceAsset


class ClaimSource(TimestampMixin, Base):
    __tablename__ = "claim_sources"
    __table_args__ = (
        Index("ix_claim_sources_claim_asset", "claim_id", "asset_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evidence_assets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_location: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance_validation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="provenance_unresolved",
    )

    claim: Mapped["Claim"] = relationship(back_populates="sources")
    asset: Mapped["EvidenceAsset"] = relationship(back_populates="claim_sources")
