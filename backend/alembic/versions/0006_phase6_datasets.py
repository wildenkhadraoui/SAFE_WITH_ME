"""Phase 6 dataset registry, normalized records, and detection evaluation tables.

Revision ID: 0006_phase6_datasets
Revises: 0005_phase5_rag
Create Date: 2026-12-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_phase6_datasets"
down_revision: str | None = "0005_phase5_rag"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dataset_registry",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False, server_default="1.0.0"),
        sa.Column("source_kind", sa.String(length=40), nullable=False, server_default="public_benchmark"),
        sa.Column("huggingface_repo_id", sa.String(length=200), nullable=True),
        sa.Column("huggingface_revision", sa.String(length=64), nullable=True),
        sa.Column("original_publisher", sa.String(length=200), nullable=False, server_default="Unknown"),
        sa.Column("original_url", sa.String(length=512), nullable=True),
        sa.Column("license_name", sa.String(length=160), nullable=False, server_default="Unspecified"),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="UNVERIFIED"),
        sa.Column("import_status", sa.String(length=32), nullable=False, server_default="registered"),
        sa.Column("validation_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("file_format", sa.String(length=20), nullable=False, server_default="csv"),
        sa.Column("filename", sa.String(length=255), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("feature_schema", sa.JSON(), nullable=False),
        sa.Column("label_taxonomy", sa.JSON(), nullable=False),
        sa.Column("import_report", sa.JSON(), nullable=False),
        sa.Column("quality_report", sa.JSON(), nullable=False),
        sa.Column("split_metadata", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dataset_registry_name", "dataset_registry", ["name"], unique=False)
    op.create_index("ix_dataset_registry_source_kind", "dataset_registry", ["source_kind"], unique=False)
    op.create_index("ix_dataset_registry_huggingface_repo_id", "dataset_registry", ["huggingface_repo_id"], unique=False)
    op.create_index("ix_dataset_registry_verification_status", "dataset_registry", ["verification_status"], unique=False)
    op.create_index("ix_dataset_registry_import_status", "dataset_registry", ["import_status"], unique=False)
    op.create_index("ix_dataset_registry_validation_status", "dataset_registry", ["validation_status"], unique=False)
    op.create_index("ix_dataset_registry_file_sha256", "dataset_registry", ["file_sha256"], unique=False)

    op.create_table(
        "dataset_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), nullable=False),
        sa.Column("record_hash", sa.String(length=64), nullable=False),
        sa.Column("row_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("original_label", sa.String(length=160), nullable=True),
        sa.Column("normalized_label", sa.String(length=24), nullable=False, server_default="unknown"),
        sa.Column("label_source", sa.String(length=24), nullable=False, server_default="original_mapped"),
        sa.Column("split", sa.String(length=16), nullable=False, server_default="unassigned"),
        sa.Column("normalized_event", sa.JSON(), nullable=False),
        sa.Column("original_fields", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["dataset_registry.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dataset_records_dataset_id", "dataset_records", ["dataset_id"], unique=False)
    op.create_index("ix_dataset_records_timestamp", "dataset_records", ["timestamp"], unique=False)
    op.create_index("ix_dataset_records_normalized_label", "dataset_records", ["normalized_label"], unique=False)
    op.create_index("ix_dataset_records_split", "dataset_records", ["split"], unique=False)
    op.create_index("ix_dataset_records_ds_split", "dataset_records", ["dataset_id", "split"], unique=False)
    op.create_index("ix_dataset_records_ds_label", "dataset_records", ["dataset_id", "normalized_label"], unique=False)
    op.create_index("ix_dataset_records_ds_hash", "dataset_records", ["dataset_id", "record_hash"], unique=True)

    op.create_table(
        "dataset_evaluations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("dataset_id", sa.String(length=36), nullable=False),
        sa.Column("split_evaluated", sa.String(length=24), nullable=False, server_default="all"),
        sa.Column("is_primary_eligible", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("records_evaluated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("excluded_unknown_labels", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("precision", sa.Float(), nullable=True),
        sa.Column("recall", sa.Float(), nullable=True),
        sa.Column("f1_score", sa.Float(), nullable=True),
        sa.Column("accuracy", sa.Float(), nullable=True),
        sa.Column("false_positive_rate", sa.Float(), nullable=True),
        sa.Column("confusion_matrix", sa.JSON(), nullable=False),
        sa.Column("per_rule_results", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["dataset_registry.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dataset_evaluations_dataset_id", "dataset_evaluations", ["dataset_id"], unique=False)
    op.create_index("ix_dataset_evaluations_created_at", "dataset_evaluations", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_dataset_evaluations_created_at", table_name="dataset_evaluations")
    op.drop_index("ix_dataset_evaluations_dataset_id", table_name="dataset_evaluations")
    op.drop_table("dataset_evaluations")

    op.drop_index("ix_dataset_records_ds_hash", table_name="dataset_records")
    op.drop_index("ix_dataset_records_ds_label", table_name="dataset_records")
    op.drop_index("ix_dataset_records_ds_split", table_name="dataset_records")
    op.drop_index("ix_dataset_records_split", table_name="dataset_records")
    op.drop_index("ix_dataset_records_normalized_label", table_name="dataset_records")
    op.drop_index("ix_dataset_records_timestamp", table_name="dataset_records")
    op.drop_index("ix_dataset_records_dataset_id", table_name="dataset_records")
    op.drop_table("dataset_records")

    op.drop_index("ix_dataset_registry_file_sha256", table_name="dataset_registry")
    op.drop_index("ix_dataset_registry_validation_status", table_name="dataset_registry")
    op.drop_index("ix_dataset_registry_import_status", table_name="dataset_registry")
    op.drop_index("ix_dataset_registry_verification_status", table_name="dataset_registry")
    op.drop_index("ix_dataset_registry_huggingface_repo_id", table_name="dataset_registry")
    op.drop_index("ix_dataset_registry_source_kind", table_name="dataset_registry")
    op.drop_index("ix_dataset_registry_name", table_name="dataset_registry")
    op.drop_table("dataset_registry")
