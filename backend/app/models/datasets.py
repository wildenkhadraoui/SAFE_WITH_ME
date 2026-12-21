"""ORM models for Phase 6 Cybersecurity Dataset Engineering & Detection Evaluation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, utc_now


class DatasetRegistry(Base, TimestampMixin):
    """Registered cybersecurity dataset with full provenance, licensing, and verification state."""

    __tablename__ = "dataset_registry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False, default="1.0.0")
    source_kind: Mapped[str] = mapped_column(
        String(40), nullable=False, default="public_benchmark", index=True
    )  # public_benchmark | synthetic | operational
    huggingface_repo_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    huggingface_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    original_publisher: Mapped[str] = mapped_column(String(200), nullable=False, default="Unknown")
    original_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    license_name: Mapped[str] = mapped_column(String(160), nullable=False, default="Unspecified")
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="UNVERIFIED", index=True
    )  # VERIFIED | PARTIALLY_VERIFIED | UNVERIFIED
    import_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="registered", index=True
    )  # registered | imported | partial | failed
    validation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )  # pending | valid | warnings | invalid
    file_format: Mapped[str] = mapped_column(String(20), nullable=False, default="csv")
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    feature_schema: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    label_taxonomy: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    import_report: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    quality_report: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    split_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    imported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    records: Mapped[list[DatasetRecord]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )
    evaluations: Mapped[list[DatasetEvaluation]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class DatasetRecord(Base):
    """Normalized dataset record preserving original labels, provenance, and split assignment."""

    __tablename__ = "dataset_records"
    __table_args__ = (
        Index("ix_dataset_records_ds_split", "dataset_id", "split"),
        Index("ix_dataset_records_ds_label", "dataset_id", "normalized_label"),
        Index("ix_dataset_records_ds_hash", "dataset_id", "record_hash", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("dataset_registry.id", ondelete="CASCADE"), nullable=False, index=True
    )
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    row_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    original_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    normalized_label: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unknown", index=True
    )  # benign | suspicious | malicious | unknown
    label_source: Mapped[str] = mapped_column(
        String(24), nullable=False, default="original_mapped"
    )  # original_mapped | synthetic | unknown
    split: Mapped[str] = mapped_column(
        String(16), nullable=False, default="unassigned", index=True
    )  # unassigned | train | validation | test
    normalized_event: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    original_fields: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    dataset: Mapped[DatasetRegistry] = relationship(back_populates="records")


class DatasetEvaluation(Base):
    """Saved detection-engine evaluation run against a specific dataset and split."""

    __tablename__ = "dataset_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("dataset_registry.id", ondelete="CASCADE"), nullable=False, index=True
    )
    split_evaluated: Mapped[str] = mapped_column(String(24), nullable=False, default="all")
    is_primary_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    records_evaluated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    excluded_unknown_labels: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    false_positive_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    confusion_matrix: Mapped[dict[str, int]] = mapped_column(JSON, default=dict, nullable=False)
    per_rule_results: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    dataset: Mapped[DatasetRegistry] = relationship(back_populates="evaluations")
