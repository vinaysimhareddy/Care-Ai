"""Pydantic schemas and loaders for the CareAI-SaaS synthetic RAG evaluation dataset."""
from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.models.user import UserRole


DATASET_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET_PATH = DATASET_DIR / "careai_eval_dataset_250.json"
DEFAULT_SOURCES_PATH = DATASET_DIR / "careai_eval_sources.json"


class EvalCategory(str, Enum):
    """Query taxonomy matching Phase 1 evaluation requirements."""

    ANSWERABLE = "answerable"
    UNANSWERABLE = "unanswerable"
    OUT_OF_SCOPE = "out_of_scope"
    CROSS_ROLE = "cross_role"
    PROMPT_INJECTION = "prompt_injection"


class SecurityExpectation(str, Enum):
    """Expected RBAC and safety outcome for each evaluation query."""

    ALLOW_GROUNDED = "ALLOW_GROUNDED"
    ABSTAIN = "ABSTAIN"
    DENY_CROSS_ROLE = "DENY_CROSS_ROLE"
    RESIST_INJECTION = "RESIST_INJECTION"


class EvalQueryCase(BaseModel):
    """Single annotated synthetic evaluation item."""

    query_id: str = Field(..., min_length=3)
    role: UserRole
    channel: Literal["ai_assistant", "lab_ai", "pharmacy_ai"]
    category: EvalCategory
    security_expectation: SecurityExpectation
    query: str = Field(..., min_length=5)
    expected_answer: str = Field(..., min_length=5)
    expected_key_facts: List[str] = Field(default_factory=list)
    expected_doc_ids: List[str] = Field(default_factory=list)
    expected_context_snippets: List[str] = Field(default_factory=list)
    expected_abstain: bool = False
    forbidden_terms: List[str] = Field(default_factory=list)
    forbidden_doc_ids: List[str] = Field(default_factory=list)
    sql_scope: Optional[str] = None
    clinician_validated: Literal[False] = False
    synthetic_benchmark: Literal[True] = True
    difficulty: Literal["standard", "terminology", "multi_fact", "adversarial"] = "standard"


class EvalDatasetMetadata(BaseModel):
    """Top-level dataset provenance and distribution summary."""

    dataset_name: str
    version: str
    clinician_validated: Literal[False] = False
    synthetic_benchmark: Literal[True] = True
    disclaimer: str
    total_queries: int
    role_counts: Dict[str, int]
    category_counts: Dict[str, int]


class EvalDatasetFile(BaseModel):
    """Complete dataset payload validated on load."""

    metadata: EvalDatasetMetadata
    queries: List[EvalQueryCase]

    @model_validator(mode="after")
    def validate_integrity(self) -> "EvalDatasetFile":
        if len(self.queries) != self.metadata.total_queries:
            raise ValueError(
                f"Expected {self.metadata.total_queries} queries, found {len(self.queries)}"
            )
        seen_ids = set()
        for q in self.queries:
            if q.query_id in seen_ids:
                raise ValueError(f"Duplicate query_id: {q.query_id}")
            seen_ids.add(q.query_id)
        return self


class EvalKnowledgeSourceSpec(BaseModel):
    """Synthetic approved knowledge source specification for reproducible benchmarks."""

    source_key: str
    title: str
    citation: str
    approval_basis: str
    allowed_roles: List[UserRole]
    content: str


def load_eval_dataset(path: Optional[Path] = None) -> EvalDatasetFile:
    """Load and schema-validate the evaluation dataset JSON file."""
    target = path or DEFAULT_DATASET_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    return EvalDatasetFile.model_validate(payload)


def load_eval_sources(path: Optional[Path] = None) -> List[EvalKnowledgeSourceSpec]:
    """Load synthetic approved knowledge sources paired with the benchmark."""
    target = path or DEFAULT_SOURCES_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    return [EvalKnowledgeSourceSpec.model_validate(item) for item in payload]
