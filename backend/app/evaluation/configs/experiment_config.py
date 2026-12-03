"""Experiment configuration presets (E0-E5) and pricing estimates."""
from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class ExperimentConfig:
    """Declarative feature-flag configuration for reproducible RAG experiments."""

    config_id: str
    name: str
    description: str
    use_rag: bool = True
    retrieval_mode: str = "dense"  # none | dense | fts | hybrid
    use_contextual_chunking: bool = False
    use_query_normalization: bool = False
    use_parent_child: bool = False
    use_multi_query: bool = False
    use_hyde: bool = False
    use_reranking: bool = False
    use_crag: bool = False
    use_claim_verification: bool = False
    top_k: int = 4
    candidate_pool_k: int = 12
    similarity_threshold: float = 0.42
    embedding_model: str = "gemini-embedding-001"
    llm_model: str = "gemini-3.5-flash-lite"

    def to_dict(self) -> Dict[str, Any]:
        """Serialize configuration for experiment logs and reports."""
        return asdict(self)


EXPERIMENT_PRESETS: Dict[str, ExperimentConfig] = {
    "E0_no_rag": ExperimentConfig(
        config_id="E0",
        name="E0_no_rag",
        description="LLM + role SQL context only (dense knowledge RAG disabled; synthetic eval only).",
        use_rag=False,
        retrieval_mode="none",
    ),
    "E1_baseline": ExperimentConfig(
        config_id="E1",
        name="E1_baseline",
        description="Existing CareAI-SaaS Role-Based Dense Naive RAG + Live SQL Context.",
        use_rag=True,
        retrieval_mode="dense",
    ),
    "E2_hybrid": ExperimentConfig(
        config_id="E2",
        name="E2_hybrid",
        description="E1 + PostgreSQL Full-Text Search + Dense RRF Hybrid Retrieval.",
        use_rag=True,
        retrieval_mode="hybrid",
        candidate_pool_k=12,
    ),
    "E3_contextual": ExperimentConfig(
        config_id="E3",
        name="E3_contextual",
        description="E2 + Contextual Chunking + Clinical Query Normalization + Parent-Child Retrieval.",
        use_rag=True,
        retrieval_mode="hybrid",
        use_contextual_chunking=True,
        use_query_normalization=True,
        use_parent_child=True,
        candidate_pool_k=12,
    ),
    "E4_rerank_crag": ExperimentConfig(
        config_id="E4",
        name="E4_rerank_crag",
        description="E3 + Reranking + Corrective RAG Relevance Gate + Citation/Claim Verification.",
        use_rag=True,
        retrieval_mode="hybrid",
        use_contextual_chunking=True,
        use_query_normalization=True,
        use_parent_child=True,
        use_reranking=True,
        use_crag=True,
        use_claim_verification=True,
        candidate_pool_k=12,
    ),
    "E5_pg_hc_rag": ExperimentConfig(
        config_id="E5",
        name="E5_pg_hc_rag",
        description="Full PG-HC-RAG (E4 + Multi-Query expansion, HyDE off by default for clinical safety).",
        use_rag=True,
        retrieval_mode="hybrid",
        use_contextual_chunking=True,
        use_query_normalization=True,
        use_parent_child=True,
        use_multi_query=True,
        use_hyde=False,
        use_reranking=True,
        use_crag=True,
        use_claim_verification=True,
        candidate_pool_k=12,
    ),
}

# Configurable estimated USD per 1M tokens (used solely for relative cost estimation).
MODEL_PRICING_PER_1M: Dict[str, Dict[str, float]] = {
    "gemini-3.5-flash-lite": {"input": 0.10, "output": 0.40},
    "gemini-flash-lite-latest": {"input": 0.10, "output": 0.40},
    "gemini-3.5-flash": {"input": 0.30, "output": 2.50},
    "gemini-flash-latest": {"input": 0.30, "output": 2.50},
    "gemini-embedding-001": {"input": 0.15, "output": 0.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "dry-run-template": {"input": 0.00, "output": 0.00},
}


def get_experiment_config(name: str = "E1_baseline") -> ExperimentConfig:
    """Resolve an experiment config by key or short ID (e.g. 'E1' -> 'E1_baseline')."""
    if name in EXPERIMENT_PRESETS:
        return EXPERIMENT_PRESETS[name]
    for preset in EXPERIMENT_PRESETS.values():
        if preset.config_id.lower() == name.lower():
            return preset
    raise KeyError(f"Unknown experiment configuration: {name}")


def estimate_cost_usd(
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
    embedding_tokens: int = 0,
    embedding_model: str = "gemini-embedding-001",
) -> float:
    """Estimate USD inference + embedding cost per query from token counts."""
    pricing = MODEL_PRICING_PER_1M.get(
        (model_name or "").strip().lower(),
        {"input": 0.10, "output": 0.40},
    )
    emb_pricing = MODEL_PRICING_PER_1M.get(
        (embedding_model or "").strip().lower(),
        {"input": 0.15, "output": 0.00},
    )
    gen_cost = (
        max(0, prompt_tokens) * pricing["input"]
        + max(0, completion_tokens) * pricing["output"]
    ) / 1_000_000.0
    emb_cost = (max(0, embedding_tokens) * emb_pricing["input"]) / 1_000_000.0
    return round(gen_cost + emb_cost, 8)
