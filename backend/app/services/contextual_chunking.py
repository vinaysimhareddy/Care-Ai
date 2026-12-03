"""Contextual chunking and section-aligned parent-child chunk builders for PG-HC-RAG."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence

PARENT_MAX_CHARACTERS = 1400
CHILD_MAX_CHARACTERS = 480
CHILD_OVERLAP = 80


@dataclass(frozen=True)
class ChunkBlueprint:
    """Intermediate specification for standard, parent, or child knowledge chunks."""

    chunk_index: int
    parent_chunk_index: Optional[int]
    chunk_role: str  # "standard" | "parent" | "child"
    section: Optional[str]
    context_prefix: Optional[str]
    content: str

    @property
    def indexed_text(self) -> str:
        """Text fed to embeddings and lexical/FTS indexing."""
        if self.context_prefix:
            return f"{self.context_prefix}\n{self.content}".strip()
        return self.content


def build_context_prefix(
    *,
    title: str,
    citation: str,
    section: Optional[str],
    allowed_roles: Sequence[str],
) -> str:
    """Build deterministic non-PHI document/section context header for chunk grounding."""
    roles_label = ",".join(sorted(str(r) for r in allowed_roles))
    sec_label = (section or "General").strip()
    return (
        f"[Document: {title.strip()} | Citation: {citation.strip()} | "
        f"Section: {sec_label} | Roles: {roles_label}]"
    )


def _slice_with_overlap(text: str, max_chars: int, overlap: int) -> List[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]
    out: List[str] = []
    start = 0
    step = max(1, max_chars - overlap)
    while start < len(cleaned):
        end = min(len(cleaned), start + max_chars)
        # Prefer ending cleanly on whitespace or sentence boundary when not at end
        if end < len(cleaned):
            space_idx = cleaned.rfind(" ", start + max_chars // 2, end)
            if space_idx > start:
                end = space_idx
        part = cleaned[start:end].strip()
        if part:
            out.append(part)
        if end >= len(cleaned):
            break
        start += step
    return out


def build_contextual_parent_child_chunks(
    *,
    title: str,
    citation: str,
    allowed_roles: Sequence[str],
    content: str,
    include_parent_child: bool = True,
) -> List[ChunkBlueprint]:
    """
    Build contextualized chunks (and optional parent-child hierarchy) preserving sections.

    Parent chunks align strictly to headings (up to PARENT_MAX_CHARACTERS); child chunks
    slice parents into focused ~480-char windows linked via `parent_chunk_index`.
    """
    from app.services.rag_service import _split_source

    raw_sections = _split_source(content)
    if not raw_sections:
        return []

    blueprints: List[ChunkBlueprint] = []
    next_idx = 0

    for sec_heading, sec_body in raw_sections:
        parent_slices = _slice_with_overlap(sec_body, PARENT_MAX_CHARACTERS, 120)
        for p_text in parent_slices:
            prefix = build_context_prefix(
                title=title,
                citation=citation,
                section=sec_heading,
                allowed_roles=allowed_roles,
            )
            if not include_parent_child:
                blueprints.append(
                    ChunkBlueprint(
                        chunk_index=next_idx,
                        parent_chunk_index=None,
                        chunk_role="standard",
                        section=sec_heading,
                        context_prefix=prefix,
                        content=p_text,
                    )
                )
                next_idx += 1
                continue

            parent_idx = next_idx
            blueprints.append(
                ChunkBlueprint(
                    chunk_index=parent_idx,
                    parent_chunk_index=None,
                    chunk_role="parent",
                    section=sec_heading,
                    context_prefix=prefix,
                    content=p_text,
                )
            )
            next_idx += 1

            child_slices = _slice_with_overlap(p_text, CHILD_MAX_CHARACTERS, CHILD_OVERLAP)
            for c_text in child_slices:
                blueprints.append(
                    ChunkBlueprint(
                        chunk_index=next_idx,
                        parent_chunk_index=parent_idx,
                        chunk_role="child",
                        section=sec_heading,
                        context_prefix=prefix,
                        content=c_text,
                    )
                )
                next_idx += 1

    return blueprints
