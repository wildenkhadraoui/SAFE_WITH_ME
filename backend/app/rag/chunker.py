"""Section- and paragraph-aware text chunking preserving provenance metadata."""

from __future__ import annotations

from dataclasses import dataclass

from app.rag.document_parser import ExtractedSegment


@dataclass(frozen=True)
class ChunkDraft:
    chunk_index: int
    content: str
    page_number: int | None = None
    section: str | None = None


def _split_large_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text along paragraph/sentence boundaries with controlled character overlap."""
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    step_limit = len(text)

    while start < step_limit:
        end = min(start + chunk_size, step_limit)
        if end < step_limit:
            # Prefer breaking on paragraph, newline, or sentence boundary.
            window = text[start:end]
            for sep in ("\n\n", "\n", ". ", " "):
                pos = window.rfind(sep)
                if pos >= int(chunk_size * 0.45):
                    end = start + pos + len(sep)
                    break

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= step_limit:
            break
        next_start = max(end - overlap, start + 1)
        start = next_start

    return chunks


def chunk_segments(
    segments: list[ExtractedSegment],
    *,
    chunk_size: int = 750,
    chunk_overlap: int = 120,
) -> list[ChunkDraft]:
    """Chunk extracted document segments while keeping page/section provenance intact."""
    if chunk_size < 100:
        raise ValueError("chunk_size must be at least 100 characters.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and strictly less than chunk_size.")

    drafts: list[ChunkDraft] = []
    chunk_idx = 0

    for seg in segments:
        pieces = _split_large_text(seg.text, chunk_size=chunk_size, overlap=chunk_overlap)
        for piece in pieces:
            drafts.append(
                ChunkDraft(
                    chunk_index=chunk_idx,
                    content=piece,
                    page_number=seg.page_number,
                    section=seg.section,
                )
            )
            chunk_idx += 1

    return drafts
