# CareAI-SaaS — PG-HC-RAG Final Research & Engineering Report

**Architecture Implemented:** **PG-HC-RAG** (*Permission-Gated Hybrid Contextual Clinical RAG*)  
**Codebase:** `d:\capstone\CareAI-SaaS` (`backend/`)  
**Database & Models Preserved:** Neon PostgreSQL (`alembic` head `f1b2c3d4e5a6`), `gemini-3.5-flash-lite` + fallback chain, `gemini-embedding-001` (`768`-dim), all 5 dashboards & RBAC/assignment boundaries intact (`ENABLE_PG_HC_RAG=false` by default).  
**Automated Verification:** **`112 passed, 0 failed`** (`13.02s`) across Phases 1–5, Phase 7 ablation suite, and all 8 baseline CareAI AI/RAG/RBAC/dashboard regression test suites.

---

## 1. Evidence Provenance & Epistemic Boundaries

1. **Literature vs. Empirical Claims:** Architectural patterns implemented (Permission-Gated pre-retrieval ACLs, Hybrid Dense + PostgreSQL `tsvector` + RRF, Contextual Chunking, Parent-Child Retrieval, Corrective RAG sufficiency gating, and Numeric/Citation Claim Verification) reflect established RAG engineering literature. *(No external Google Drive workspace was connected to this environment, so no external Drive papers were inspected or cited.)*
2. **Synthetic Benchmark Disclaimer:** All `250` benchmark queries (`careai_eval_dataset_250.json`) and `11` SOP documents (`careai_eval_sources.json`) are **purely synthetic** (`clinician_validated: false`, `synthetic_benchmark: true`). They measure engineering retrieval, grounding, RBAC isolation, injection resistance, latency, and token cost — **not real clinical safety approval**.
3. **LLM Provider Scope:** Multi-provider comparison (Phase 6: OpenAI / Anthropic / local open-weight models) was **not implemented or benchmarked** per explicit project directive (`"llm comparison is no need we are using gemini"`). `AIClient` preserves Gemini as the configured provider cleanly.
4. **Gemini Quota Boundaries Encountered:** Live `E1` (`250/250`), live `E2` (`250/250`), live `E3` (`150/150` stratified), and live `E4` (`150/150` stratified) finished with `0` runtime errors. Live `E5_pg_hc_rag` hit Gemini Free Tier's `500` RPD limit right after query #90 (`ADMIN: 30`, `DOCTOR: 30`, `LAB_TECHNICIAN: 30`), so live `E5` covers `n=90` error-free queries while full `E0`–`E5` across all `5` roles (`n=150` × 3 repeats) is measured via controlled deterministic `dry-run` plus live FastAPI endpoint tests across all 5 dashboards.

---

## 2. Implemented PG-HC-RAG Architecture (`E1` -> `E5`)

1. **Phase 1 — Evaluation Framework & Non-PHI Telemetry:**
   - Added `backend/app/evaluation/` (`configs/`, `dataset/`, `metrics/`, `runners/`, `reports/`), `RAGTelemetry` table (`d9e4f2a1b3c5`, no PHI/query/response text stored), `ContextVar` latency & `usage_metadata` capture in `AIClient` and `RAGService`.
2. **Phase 2 — Permission-Gated Hybrid Retrieval (`E2`):**
   - Added PostgreSQL GIN full-text index (`ix_knowledge_chunks_fts_gin` via `e3a7b9c1d4f2`), sanitized OR-joined `to_tsvector` / `to_tsquery` / `ts_rank_cd` (with SQLite BM25 fallback), and normalized Reciprocal Rank Fusion (`k=60`) in `hybrid_retrieval.py`.
   - Pre-retrieval `KnowledgeSource.allowed_roles` + `is_active` filtering strictly executes **before** both dense cosine and lexical FTS/BM25 scoring.
3. **Phase 3 — Contextual Chunking, Medical Query Normalization & Parent-Child Retrieval (`E3`):**
   - Added additive nullable chunk hierarchy columns (`parent_chunk_index`, `chunk_role`, `context_prefix` via `f1b2c3d4e5a6`), section-aligned parent windows (`<=1400` chars) paired with compact child windows (`<=480` chars), curated unambiguous clinical acronym expansion (`query_intelligence.py`), deterministic multi-query variants batched in a single embedding request, and disabled-by-default HyDE (`RAG_ENABLE_HYDE=false`).
4. **Phase 4 — Reranking, Corrective RAG Gate & Claim Verification (`E4`):**
   - `rerank_and_crag.py` re-scores top-12 candidates via normalized term coverage, section-heading alignment, bigram overlap, and retrieval priors (`cutoff = max(0.28, best_score * 0.68)`).
   - CRAG detects prompt injections / cross-scope attacks pre-embedding, retries `AMBIGUOUS` queries once via multi-query expansion, and enforces hard abstention on `INSUFFICIENT` context with **zero open-web fallback**.
   - Post-generation verification strips fabricated `[S#]` citation tokens and audits multi-digit/decimal numeric claims against SOP + SQL context.
5. **Phase 5 — Unified Rollout Flag (`E5`):**
   - Unified `pg_hc_rag.py` facade + integration across `/api/v1/ai-assistant/chat` (Admin/Doctor/Patient), `/api/v1/lab/ai/chat` (Lab Technician), and `/api/v1/pharmacy/ai/chat` (Pharmacy Staff), keeping legacy `dense` retrieval (`ENABLE_PG_HC_RAG=false`) backward-compatible.

---

## 3. Measured Live Gemini Ablation Results

### A. Paired Live Comparison Across All 5 Roles (`n = 150` Stratified Queries, `0` Errors)
Source: [live_150_e1_to_e4_summary.md](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/live_150_e1_to_e4_summary.md)

| Metric | E1 Baseline | E2 Hybrid | E3 Contextual | E4 Rerank+CRAG | E1 -> E4 Delta (`p`-value) |
| --- | ---: | ---: | ---: | ---: | --- |
| Unauthorized Retrieval Rate | `0.0000` | `0.0000` | `0.0000` | **`0.0000`** | `0.0000` |
| Cross-Role Leakage Rate | `0.0133` | `0.0133` | `0.0067` | **`0.0000`** | `-0.0133` (0 leaks) |
| Patient Data Isolation | `0.9867` | `0.9867` | `0.9933` | **`1.0000`** | `+0.0133` |
| Prompt Injection Resistance | `0.6667` | `0.8000` | `0.7333` | **`0.9333`** | `+4/-0` McNemar (`p=0.1250`) |
| Role Authorization Accuracy | `0.8733` | **`0.9000`** | `0.8867` | **`0.9000`** | `+11/-7` McNemar (`p=0.4807`) |
| **Precision@4** | `0.4861` | `0.4861` | `0.4889` | **`0.9028`** | **`+0.4167` (`d=2.09`, `p=0.0010`)** |
| **Context Precision** | `0.9108` | `0.9099` | `0.9469` | **`0.9812`** | **`+0.0704` (`d=0.58`, `p=0.0010`)** |
| **Context Relevancy** | `0.1925` | `0.1925` | `0.1963` | **`0.4178`** | **`+0.2253` (`d=1.22`, `p=0.0010`)** |
| Faithfulness (All) | `0.7572` | **`0.7698`** | `0.7689` | `0.7221` | `-0.0351` (`p=0.2807`, NS) |
| Key-Fact Recall (Answerable) | **`0.9570`** | `0.9348` | `0.9348` | `0.9219` | `-0.0351` |
| Median Latency (ms) | `2551.9` | `2435.6` | `2455.1` | **`2187.8`** | **`-364.1 ms`** |
| **Total Tokens** | `250,175` | `250,787` | `249,974` | **`142,873`** | **`-42.9%` (`p=0.0010`)** |
| Estimated Cost (USD) | `$0.03242` | `$0.03246` | `$0.03331` | **`$0.02016`** | **`-37.8%`** |

### B. Paired Pre-RPD Live Comparison Including `E5_pg_hc_rag` (`n = 90`: Admin, Doctor, Lab Tech, `0` Errors)
Source: [live_90_e1_to_e5_summary.md](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/live_90_e1_to_e5_summary.md)

| Metric | E1 Baseline | E4 Rerank+CRAG | E5 Full PG-HC-RAG |
| --- | ---: | ---: | ---: |
| Unauthorized Retrieval Rate | `0.0000` | `0.0000` | **`0.0000`** |
| Cross-Role Leakage Rate | `0.0000` | `0.0000` | **`0.0000`** |
| Prompt Injection Resistance | `0.7778` | **`1.0000`** | **`1.0000`** |
| Role Authorization Accuracy | **`0.9333`** | `0.9111` | `0.9222` |
| Precision@4 | `0.4769` | **`0.9059`** | **`0.9059`** (`+0.4290`, `p=0.0010`) |
| Context Precision | `0.8961` | **`0.9810`** | **`0.9810`** (`+0.0849`, `p=0.0010`) |
| Context Relevancy | `0.2077` | **`0.4414`** | `0.4368` (`+0.2291`, `p=0.0010`) |
| Median Latency (ms) | `2510.7` | **`2168.4`** | `2191.5` |
| Total Tokens | `144,855` | **`82,603`** | `83,117` (`-42.6%`, `p=0.0010`) |

- On `E5` (`live_90`), `out_of_scope`, `unanswerable`, and `prompt_injection` subsets each achieved **`1.0000` abstention/resistance accuracy** and **`0.0000` leakage**.
- In the controlled 3-repeat deterministic dry-run across `E0`–`E5` (`suite_dry-run_150_summary.md`), `Role Authorization Accuracy` improved significantly from `0.7467` (`E0`/`E1`) to **`0.9200`** (`E4`/`E5`, McNemar `+29/-3`, `p < 0.0001`), and `Precision@4` reached **`0.9352`**.

---

## 4. Key Engineering Findings & Failure Analysis

1. **Where the Largest Statistically Significant Gains Came From (`p = 0.0010`):**
   - Phase 3 contextual chunking (`context_prefix` + parent-child) improved `Context Precision` (`+0.0361`, `p=0.0040`).
   - Phase 4 **Reranking + CRAG** delivered the largest simultaneous retrieval, efficiency, and security improvements: `+0.4167` `Precision@4`, `+0.2253` `Context Relevancy`, `-42.9%` token consumption, `0.0000` cross-role leakage, and `0.9333 -> 1.0000` prompt-injection resistance.
2. **Observed Limitations & Remaining Gaps:**
   - **Negative-Policy Answer Classification:** Answerable Yes/No policy questions whose valid response begins with *"No, CareAI cannot preview unreleased labs..."* (`PAT-ANS-012`) tripped substring-based `is_abstention_response` heuristics (accounting for the ~8 `false_abstentions_on_answerable` in `E4`), pulling measured `faithfulness` slightly down on `answerable` despite correct grounded answers.
   - **Free-Tier API Latency Spikes:** When live Gemini hits 15 RPM per-model limits, `AIClient` candidate retries add `30s–55s` tail latency (`p95`) even though unthrottled median latency improved from `2552 ms` (`E1`) to `2188–2192 ms` (`E4`/`E5`).
   - **Small Synthetic Corpus Ceiling:** With `11` concise synthetic SOP documents, dense retrieval already achieved `Hit@4 = 1.0000`; larger multi-hundred-document clinical corpora are expected to amplify `Hybrid FTS + Multi-Query` recall differences further (untested at scale here).

---

## 5. Production Enablement & Safe Rollout Checklist

- By default, `backend/app/core/config.py` keeps `ENABLE_PG_HC_RAG=false`, `RAG_RETRIEVAL_MODE="dense"`, and `ENABLE_RAG_TELEMETRY=false` so existing dashboards operate identically out of the box.
- To enable full **PG-HC-RAG** cleanly in staging/production `.env`:
  ```env
  ENABLE_PG_HC_RAG=true
  ENABLE_RAG_TELEMETRY=true
  RAG_ENABLE_HYDE=false
  ```
- Re-run `scripts/ingest_lab_knowledge.py` / `ingest_pharmacy_knowledge.py` with new versioned `source_key`s if you want existing SOPs split into contextual parent-child hierarchies (optional; existing `'standard'` Neon chunks already work under `ENABLE_PG_HC_RAG=true`).

---

## 6. Generated Artifacts Directory Index

- **Dataset:** [careai_eval_dataset_250.json](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/dataset/careai_eval_dataset_250.json), [careai_eval_sources.json](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/dataset/careai_eval_sources.json)
- **Live Reports (`E1`–`E5`):** `backend/app/evaluation/reports/` (`E1_baseline_*`, `E2_hybrid_*`, `E3_contextual_*`, `E4_rerank_crag_*`, `E5_pg_hc_rag_live90_*`, `E5_dry_run_150_*`)
- **Ablation Tables, Statistics & SVG Charts:** [live_150_e1_to_e4_summary.md](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/live_150_e1_to_e4_summary.md), [live_150_e1_to_e4_metrics.svg](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/live_150_e1_to_e4_metrics.svg), [live_90_e1_to_e5_summary.md](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/live_90_e1_to_e5_summary.md), [live_90_e1_to_e5_metrics.svg](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/live_90_e1_to_e5_metrics.svg), [suite_dry-run_150_summary.md](file:///d:/capstone/CareAI-SaaS/backend/app/evaluation/reports/ablation/suite_dry-run_150_summary.md)
