"""Pydantic schemas for Phase 6 Cybersecurity Dataset Engineering & Detection Evaluation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SourceKind = Literal["public_benchmark", "synthetic", "operational"]
VerificationStatus = Literal["VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED"]
SplitName = Literal["train", "validation", "test", "all"]


class CatalogDatasetItem(BaseModel):
    name: str
    version: str
    source_kind: SourceKind
    huggingface_repo_id: str | None = None
    huggingface_revision: str | None = None
    hf_filename: str | None = None
    original_publisher: str
    original_url: str | None = None
    license_name: str
    verification_status: VerificationStatus
    file_format: str
    notes: str = ""


class DatasetCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    version: str = Field(default="1.0.0", max_length=64)
    source_kind: SourceKind = "public_benchmark"
    huggingface_repo_id: str | None = Field(default=None, max_length=200)
    huggingface_revision: str | None = Field(default=None, max_length=64)
    original_publisher: str = Field(default="Unknown", max_length=200)
    original_url: str | None = Field(default=None, max_length=512)
    license_name: str = Field(default="Unspecified", max_length=160)
    verification_status: VerificationStatus = "UNVERIFIED"
    file_format: str = Field(default="csv", max_length=20)
    notes: str = Field(default="", max_length=2000)


class DatasetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    version: str
    source_kind: str
    huggingface_repo_id: str | None = None
    huggingface_revision: str | None = None
    original_publisher: str
    original_url: str | None = None
    license_name: str
    verification_status: str
    import_status: str
    validation_status: str
    file_format: str
    filename: str | None = None
    file_sha256: str | None = None
    file_size_bytes: int
    record_count: int
    valid_record_count: int
    rejected_record_count: int
    duplicate_record_count: int
    imported_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DatasetDetail(DatasetSummary):
    feature_schema: list[str] = Field(default_factory=list)
    label_taxonomy: dict[str, str] = Field(default_factory=dict)
    import_report: dict[str, Any] = Field(default_factory=dict)
    quality_report: dict[str, Any] = Field(default_factory=dict)
    split_metadata: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""


class PaginatedDatasetsResponse(BaseModel):
    items: list[DatasetSummary]
    total: int
    page: int
    page_size: int
    total_pages: int


class DatasetImportResponse(BaseModel):
    dataset: DatasetDetail
    import_report: dict[str, Any]


class DatasetSplitRequest(BaseModel):
    train_ratio: float = Field(default=0.70, gt=0.0, lt=1.0)
    val_ratio: float = Field(default=0.15, gt=0.0, lt=1.0)
    test_ratio: float = Field(default=0.15, gt=0.0, lt=1.0)
    seed: int = Field(default=42, ge=0, le=1_000_000)
    prefer_temporal: bool = True


class DatasetEvaluateRequest(BaseModel):
    split: SplitName = "test"


class PerRuleEvaluationResult(BaseModel):
    rule_key: str
    name: str
    severity: str
    status: Literal["APPLICABLE", "NOT_APPLICABLE"] = "APPLICABLE"
    applicability_reason: str = ""
    tp: int
    fp: int
    tn: int
    fn: int
    precision: float | None = None
    recall: float | None = None
    f1_score: float | None = None
    accuracy: float | None = None
    false_positive_rate: float | None = None


class DatasetEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    split_evaluated: str
    is_primary_eligible: bool
    records_evaluated: int
    excluded_unknown_labels: int
    precision: float | None = None
    recall: float | None = None
    f1_score: float | None = None
    accuracy: float | None = None
    false_positive_rate: float | None = None
    confusion_matrix: dict[str, int]
    per_rule_results: list[dict[str, Any]]
    limitations: list[str]
    created_at: datetime


class DatasetAIExamplesResponse(BaseModel):
    dataset_id: str
    dataset_name: str
    verification_status: str
    split: str
    total: int
    note: str
    examples: list[dict[str, Any]]
