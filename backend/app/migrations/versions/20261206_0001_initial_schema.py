"""Initial PROTOCOL ZERO Day 1 schema

Revision ID: 20261206_0001
Revises:
Create Date: 2026-12-06 00:18:00+00:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261206_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("domain_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_synthetic_demo", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_incidents_domain_id", "incidents", ["domain_id"], unique=False)
    op.create_index(
        "ix_incidents_domain_status", "incidents", ["domain_id", "status"], unique=False
    )
    op.create_index("ix_incidents_created_at", "incidents", ["created_at"], unique=False)

    op.create_table(
        "evidence_assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("declared_mime_type", sa.String(length=128), nullable=False),
        sa.Column("detected_mime_type", sa.String(length=128), nullable=False),
        sa.Column("byte_size", sa.BigInteger(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("integrity_status", sa.String(length=32), nullable=False),
        sa.Column("scan_status", sa.String(length=32), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("extracted_text_cache", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("media_duration_sec", sa.Float(), nullable=True),
        sa.Column("image_width", sa.Integer(), nullable=True),
        sa.Column("image_height", sa.Integer(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(
        "ix_evidence_assets_incident_id", "evidence_assets", ["incident_id"], unique=False
    )
    op.create_index(
        "ix_evidence_incident_status",
        "evidence_assets",
        ["incident_id", "processing_status"],
        unique=False,
    )
    op.create_index("ix_evidence_sha256", "evidence_assets", ["sha256"], unique=False)

    op.create_table(
        "claims",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject", sa.String(length=128), nullable=False),
        sa.Column("predicate", sa.String(length=128), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("claim_type", sa.String(length=32), nullable=False),
        sa.Column("claim_nature", sa.String(length=32), nullable=False),
        sa.Column("provenance_status", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("model_confidence", sa.Float(), nullable=True),
        sa.Column("extraction_model", sa.String(length=128), nullable=False),
        sa.Column("extraction_model_version", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("extraction_request_id", sa.String(length=128), nullable=False),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claims_incident_id", "claims", ["incident_id"], unique=False)
    op.create_index(
        "ix_claims_incident_subject", "claims", ["incident_id", "subject"], unique=False
    )
    op.create_index(
        "ix_claims_verification_status", "claims", ["verification_status"], unique=False
    )

    op.create_table(
        "claim_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_location", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column("provenance_validation_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["evidence_assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claim_sources_claim_id", "claim_sources", ["claim_id"], unique=False)
    op.create_index("ix_claim_sources_asset_id", "claim_sources", ["asset_id"], unique=False)
    op.create_index(
        "ix_claim_sources_claim_asset", "claim_sources", ["claim_id", "asset_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_claim_sources_claim_asset", table_name="claim_sources")
    op.drop_index("ix_claim_sources_asset_id", table_name="claim_sources")
    op.drop_index("ix_claim_sources_claim_id", table_name="claim_sources")
    op.drop_table("claim_sources")

    op.drop_index("ix_claims_verification_status", table_name="claims")
    op.drop_index("ix_claims_incident_subject", table_name="claims")
    op.drop_index("ix_claims_incident_id", table_name="claims")
    op.drop_table("claims")

    op.drop_index("ix_evidence_sha256", table_name="evidence_assets")
    op.drop_index("ix_evidence_incident_status", table_name="evidence_assets")
    op.drop_index("ix_evidence_assets_incident_id", table_name="evidence_assets")
    op.drop_table("evidence_assets")

    op.drop_index("ix_incidents_created_at", table_name="incidents")
    op.drop_index("ix_incidents_domain_status", table_name="incidents")
    op.drop_index("ix_incidents_domain_id", table_name="incidents")
    op.drop_table("incidents")
