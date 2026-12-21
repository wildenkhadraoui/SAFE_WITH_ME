"""Safe multi-format document extraction and validation for SAFE_WITH_ME RAG."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "pdf",
    ".txt": "txt",
    ".md": "markdown",
    ".markdown": "markdown",
    ".docx": "docx",
    ".json": "json",
    ".csv": "csv",
}

_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")


@dataclass(frozen=True)
class ExtractedSegment:
    """Logical text unit preserving page/section metadata prior to chunking."""

    text: str
    page_number: int | None = None
    section: str | None = None


def sanitize_filename(filename: str) -> str:
    """Prevent path traversal and strip unsafe characters from uploaded filenames."""
    base = Path(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip(" ._")
    if not cleaned:
        raise ValueError("Invalid filename.")
    return cleaned[:200]


def validate_upload(filename: str, size_bytes: int, max_upload_mb: int) -> tuple[str, str]:
    """Validate uploaded filename extension and file size limits."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file format '{ext}'. Allowed formats: {allowed}.")
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    max_bytes = max_upload_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise ValueError(
            f"File exceeds maximum allowed size of {max_upload_mb} MB ({size_bytes} bytes)."
        )
    return safe_name, SUPPORTED_EXTENSIONS[ext]


def clean_text(text: str) -> str:
    """Normalize line endings, drop control chars, and collapse excessive whitespace."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _CTRL_RE.sub("", normalized)
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in normalized.splitlines()]
    joined = "\n".join(lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def _parse_markdown_or_text(text: str) -> list[ExtractedSegment]:
    segments: list[ExtractedSegment] = []
    current_section: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        content = clean_text("\n".join(buffer))
        if content:
            segments.append(ExtractedSegment(text=content, section=current_section))
        buffer.clear()

    for line in text.replace("\r\n", "\n").splitlines():
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", line.strip())
        if heading_match:
            flush()
            current_section = heading_match.group(2).strip()[:200]
            buffer.append(line.strip())
        else:
            buffer.append(line)
    flush()
    return segments


def _parse_pdf(data: bytes) -> list[ExtractedSegment]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("PDF extraction requires 'pypdf' to be installed.") from exc

    reader = PdfReader(io.BytesIO(data))
    segments: list[ExtractedSegment] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = clean_text(page.extract_text() or "")
        if extracted:
            segments.append(ExtractedSegment(text=extracted, page_number=idx, section=f"Page {idx}"))
    return segments


def _parse_docx(data: bytes) -> list[ExtractedSegment]:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("DOCX extraction requires 'python-docx' to be installed.") from exc

    doc = Document(io.BytesIO(data))
    segments: list[ExtractedSegment] = []
    current_section: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        content = clean_text("\n".join(buffer))
        if content:
            segments.append(ExtractedSegment(text=content, section=current_section))
        buffer.clear()

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "").lower()
        if style_name.startswith("heading"):
            flush()
            current_section = text[:200]
        buffer.append(text)
    flush()
    return segments


def _parse_json(text: str) -> list[ExtractedSegment]:
    parsed = json.loads(text)
    if isinstance(parsed, list):
        segments: list[ExtractedSegment] = []
        for idx, item in enumerate(parsed, start=1):
            content = clean_text(json.dumps(item, indent=2, ensure_ascii=False))
            if content:
                segments.append(ExtractedSegment(text=content, section=f"Entry {idx}"))
        return segments
    return [ExtractedSegment(text=clean_text(json.dumps(parsed, indent=2, ensure_ascii=False)), section="JSON Root")]


def _parse_csv(text: str) -> list[ExtractedSegment]:
    reader = csv.DictReader(io.StringIO(text))
    segments: list[ExtractedSegment] = []
    batch: list[str] = []
    batch_idx = 1
    for row in reader:
        row_text = "; ".join(f"{k}: {v}" for k, v in row.items() if k is not None and v not in (None, ""))
        if row_text:
            batch.append(row_text)
        if len(batch) >= 10:
            segments.append(ExtractedSegment(text=clean_text("\n".join(batch)), section=f"Rows {batch_idx}-{batch_idx + len(batch) - 1}"))
            batch_idx += len(batch)
            batch.clear()
    if batch:
        segments.append(ExtractedSegment(text=clean_text("\n".join(batch)), section=f"Rows {batch_idx}-{batch_idx + len(batch) - 1}"))
    return segments


def extract_segments(file_format: str, data: bytes) -> list[ExtractedSegment]:
    """Dispatch extraction safely according to validated file format."""
    if file_format == "pdf":
        segments = _parse_pdf(data)
    elif file_format == "docx":
        segments = _parse_docx(data)
    else:
        text = data.decode("utf-8", errors="replace")
        if file_format in {"txt", "markdown"}:
            segments = _parse_markdown_or_text(text)
        elif file_format == "json":
            segments = _parse_json(text)
        elif file_format == "csv":
            segments = _parse_csv(text)
        else:
            raise ValueError(f"Unsupported format: {file_format}")

    if not segments:
        raise ValueError("No readable text content could be extracted from this document.")
    return segments
