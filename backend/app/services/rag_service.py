"""Small-corpus, role-scoped RAG ingestion and retrieval services."""
import hashlib
import logging
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Sequence

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.client import AIProviderUnavailableError, ai_client
from app.core.config import settings
from app.models.rag import KnowledgeChunk, KnowledgeSource
from app.models.user import User, UserRole
from app.schemas.rag import KnowledgeSourceCreate

logger = logging.getLogger("healthcare.ai.rag")

CHUNK_CHARACTERS = 1200
CHUNK_OVERLAP = 160
EMBEDDING_BATCH_SIZE = 16
MAX_RETRIEVAL_RESULTS = 4
MIN_COSINE_SIMILARITY = 0.42


@dataclass(frozen=True)
class RetrievedEvidence:
    source_key: str
    title: str
    citation: str
    section: str | None
    content: str
    score: float


def _split_source(content: str) -> List[tuple[str | None, str]]:
    """Split markdown/plain text into bounded excerpts while retaining section headings."""
    sections: List[tuple[str | None, List[str]]] = []
    current_heading: str | None = None
    current_lines: List[str] = []

    for line in content.splitlines():
        heading = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line.strip())
        if heading:
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = heading.group(1).strip()[:255]
            current_lines = []
        elif line.strip():
            current_lines.append(line.strip())

    if current_lines:
        sections.append((current_heading, current_lines))
    if not sections and content.strip():
        sections.append((None, [content.strip()]))

    chunks: List[tuple[str | None, str]] = []
    for heading, lines in sections:
        text = "\n".join(lines)
        start = 0
        while start < len(text):
            end = min(start + CHUNK_CHARACTERS, len(text))
            if end < len(text):
                boundary = text.rfind("\n", start, end)
                if boundary <= start + CHUNK_CHARACTERS // 2:
                    boundary = text.rfind(" ", start, end)
                if boundary > start + CHUNK_CHARACTERS // 2:
                    end = boundary
            excerpt = text[start:end].strip()
            if excerpt:
                chunks.append((heading, excerpt))
            if end >= len(text):
                break
            start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def _cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if not left or len(left) != len(right):
        return -1.0
    dot = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(value) ** 2 for value in left))
    right_norm = math.sqrt(sum(float(value) ** 2 for value in right))
    if not left_norm or not right_norm:
        return -1.0
    return dot / (left_norm * right_norm)


class RAGService:
    """Ingest admin-approved non-patient sources and retrieve only role-permitted chunks."""

    @staticmethod
    def _embed_batches(texts: Sequence[str], task_type: str) -> List[List[float]]:
        vectors: List[List[float]] = []
        for offset in range(0, len(texts), EMBEDDING_BATCH_SIZE):
            batch = list(texts[offset : offset + EMBEDDING_BATCH_SIZE])
            vectors.extend(ai_client.embed_texts(batch, task_type))
        return vectors

    def add_approved_source(
        self, db: Session, admin_user: User, request: KnowledgeSourceCreate
    ) -> tuple[KnowledgeSource, int, bool]:
        """Create an immutable versioned source; never overwrite or reactivate one."""
        if admin_user.role != UserRole.ADMIN or not admin_user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required.")

        normalized_content = request.content.replace("\r\n", "\n").strip()
        content_hash = hashlib.sha256(normalized_content.encode("utf-8")).hexdigest()
        existing = db.query(KnowledgeSource).filter(
            KnowledgeSource.source_key == request.source_key
        ).first()
        if existing:
            same_source = (
                existing.content_sha256 == content_hash
                and existing.title == request.title
                and existing.citation == request.citation
                and existing.approval_basis == request.approval_basis
                and existing.allowed_roles == [role.value for role in request.allowed_roles]
            )
            if same_source and existing.is_active:
                return existing, len(existing.chunks), False
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Knowledge source keys are immutable; use a new versioned source_key.",
            )

        sections = _split_source(normalized_content)
        if not sections:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Source text is empty.")

        try:
            vectors = self._embed_batches(
                [chunk for _, chunk in sections], "RETRIEVAL_DOCUMENT"
            )
        except AIProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini embeddings are unavailable; the source was not stored.",
            ) from exc
        except Exception as exc:
            logger.warning("Knowledge source embedding failed (%s).", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Knowledge source embeddings could not be generated.",
            ) from exc

        if len(vectors) != len(sections):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The embedding provider returned an incomplete response.",
            )

        source = KnowledgeSource(
            source_key=request.source_key,
            title=request.title,
            citation=request.citation,
            approval_basis=request.approval_basis,
            content_sha256=content_hash,
            allowed_roles=[role.value for role in request.allowed_roles],
            approved_by_user_id=admin_user.id,
            is_active=True,
        )
        source.chunks = [
            KnowledgeChunk(
                chunk_index=index,
                section=section,
                content=chunk,
                embedding=vector,
                embedding_model=settings.RAG_EMBEDDING_MODEL,
            )
            for index, ((section, chunk), vector) in enumerate(zip(sections, vectors))
        ]
        db.add(source)
        try:
            db.commit()
            db.refresh(source)
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A knowledge source with this source_key already exists.",
            ) from exc
        except Exception:
            db.rollback()
            raise
        return source, len(sections), True

    @staticmethod
    def list_sources(db: Session) -> List[tuple[KnowledgeSource, int]]:
        sources = db.query(KnowledgeSource).order_by(KnowledgeSource.created_at.desc()).all()
        return [(source, len(source.chunks)) for source in sources]

    @staticmethod
    def deactivate_source(
        db: Session, admin_user: User, source_key: str
    ) -> KnowledgeSource:
        if admin_user.role != UserRole.ADMIN or not admin_user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required.")
        source = db.query(KnowledgeSource).filter(
            KnowledgeSource.source_key == source_key
        ).first()
        if source is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge source not found.")
        if source.is_active:
            source.is_active = False
            source.deactivated_by_user_id = admin_user.id
            source.deactivated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(source)
        return source

    def retrieve(
        self,
        db: Session,
        user: User,
        query_text: str,
        limit: int = MAX_RETRIEVAL_RESULTS,
    ) -> List[RetrievedEvidence]:
        """Filter allowed source IDs before loading or ranking any chunk content."""
        role_value = user.role.value if isinstance(user.role, UserRole) else str(getattr(user, "role", "") or "")
        if not role_value or not query_text.strip():
            return []
        allowed_sources = db.query(
            KnowledgeSource.id, KnowledgeSource.allowed_roles
        ).filter(KnowledgeSource.is_active.is_(True)).all()
        role_key = role_value
        allowed_ids = [
            source_id
            for source_id, roles in allowed_sources
            if isinstance(roles, list) and role_key in roles
        ]
        if not allowed_ids:
            return []

        chunks = (
            db.query(KnowledgeChunk, KnowledgeSource)
            .join(KnowledgeSource, KnowledgeSource.id == KnowledgeChunk.source_id)
            .filter(
                KnowledgeChunk.source_id.in_(allowed_ids),
                KnowledgeSource.is_active.is_(True),
            )
            .all()
        )
        if not chunks:
            return []

        try:
            query_vector = ai_client.embed_texts([query_text.strip()], "RETRIEVAL_QUERY")[0]
        except AIProviderUnavailableError:
            logger.info("RAG query embedding unavailable; retrieval returned no evidence.")
            return []
        except Exception as exc:
            logger.warning("RAG query embedding failed (%s).", type(exc).__name__)
            return []

        ranked: List[RetrievedEvidence] = []
        for chunk, source in chunks:
            if chunk.embedding_model != settings.RAG_EMBEDDING_MODEL:
                continue
            score = _cosine_similarity(query_vector, chunk.embedding or [])
            if score >= MIN_COSINE_SIMILARITY:
                ranked.append(
                    RetrievedEvidence(
                        source_key=source.source_key,
                        title=source.title,
                        citation=source.citation,
                        section=chunk.section,
                        content=chunk.content,
                        score=score,
                    )
                )
        ranked.sort(key=lambda evidence: evidence.score, reverse=True)
        return ranked[: max(1, min(limit, MAX_RETRIEVAL_RESULTS))]


rag_service = RAGService()
