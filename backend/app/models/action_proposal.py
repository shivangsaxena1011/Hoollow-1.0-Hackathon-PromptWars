import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.action_approval import ActionApproval


class ActionProposal(TimestampMixin, Base):
    __tablename__ = "action_proposals"
    __table_args__ = (
        Index("ix_action_proposals_incident_gate", "incident_id", "gate_status"),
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
    adapter_type: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    gate_status: Mapped[str] = mapped_column(String(32), nullable=False, default="blocked")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    blocking_reasons: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    required_roles: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)

    approvals: Mapped[list["ActionApproval"]] = relationship(
        back_populates="action",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
