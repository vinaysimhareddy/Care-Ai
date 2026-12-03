# CareAI-SaaS — Healthcare Management SaaS with Role-Based RAG & PG-HC-RAG

![Python](https://img.shields.io/badge/Python-3.12%2B-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi)
![React](https://img.shields.io/badge/React-18.2-61DAFB?logo=react)
![Vite](https://img.shields.io/badge/Vite-5.4-646CFF?logo=vite)
![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini%203.5%20Flash%20Lite-4285F4?logo=google)
![RAG Tests](https://img.shields.io/badge/AI%2FRAG%2FRBAC%20Suite-112%2F112%20Passing-success)
![Frontend Build](https://img.shields.io/badge/Vite%20Build-Passing-success)

---

## 1. Project Overview

**CareAI-SaaS** is a multi-role clinical workflow and diagnostic healthcare management platform built with **FastAPI**, **React/Vite**, **PostgreSQL (Neon)**, and **Google Gemini**. It provides isolated workspaces for five healthcare roles—**Admin**, **Doctor**, **Patient**, **Laboratory Technician**, and **Pharmacy Staff**—backed by stateless JWT authentication, Role-Based Access Control (RBAC), purpose-scoped assignment auditing, and **Role-Based Retrieval-Augmented Generation (RAG)**.

In addition to the production baseline RAG pipeline (`E1_baseline`), the repository includes an implemented, feature-flagged upgrade—**PG-HC-RAG (Permission-Gated Hybrid Contextual Clinical RAG)**—along with a synthetic 250-query benchmark, non-PHI telemetry, and an `E0`–`E5` ablation evaluation suite.

---

## 2. Key Features (All 5 Dashboards)

All five dashboards share a responsive collapsible left sidebar (`Sidebar.jsx`, `DashboardLayout.jsx`) on desktop/tablet and a drawer overlay on mobile:

- **Admin Dashboard:** Doctor credential verification (`PENDING` → `APPROVED`/`REJECTED`), staff account provisioning & verification (`is_verified`), assignment management (`LabAssignment`, `PharmacyAssignment`), anonymized system metrics, and Knowledge Source management (`POST/GET/DELETE /api/v1/ai-assistant/knowledge-sources`). Blocked from reading private patient medical documents.
- **Doctor Dashboard:** Availability scheduling, outpatient appointment queue, digital prescription authoring (`Prescription`, `PrescriptionItem`), AI drug interaction & allergy screening, laboratory test ordering (`ROUTINE` / `URGENT` / `STAT`), lab result release (`is_released` via `LabOrderStatus.RELEASED`), and grounded CareAI clinical copilot.
- **Patient Dashboard:** Doctor discovery & appointment booking, prescription tracking, released-only laboratory report viewing (verified-but-unreleased reports remain hidden), encrypted medical document uploads & AI analysis, and grounded patient portal assistant with emergency red-flag triage.
- **Laboratory Dashboard:** Assignment-scoped specimen worklist (`LabAssignment`), specimen collection & rejection condition tracking (`ACCEPTABLE`, `HEMOLYZED`, `CLOTTED`, `INSUFFICIENT`, `CONTAMINATED`), result entry, critical panic-value flagging, `verify_and_release`, and the grounded **Laboratory AI & RAG Assistant** (`/api/v1/lab/ai/*`).
- **Pharmacy Dashboard:** Assignment-scoped prescription fulfillment (`PharmacyAssignment`, `PRESCRIBED` → `UNDER_REVIEW` → `READY` → `DISPENSED`), live medicine inventory & low-stock reorder tracking (`PharmacyInventory`), and the grounded **Pharmacy AI & RAG Assistant** (`/api/v1/pharmacy/ai/*`).

---

## 3. AI and RAG Architecture

### Baseline Production RAG (`E1_baseline`, Active by Default)
1. **Role-Based Access Control Pre-Filtering:** `RAGService.retrieve()` queries `KnowledgeSource.allowed_roles` and `is_active=True` **before** loading or ranking any `KnowledgeChunk` content.
2. **Document Ingestion & Chunking:** Administrators attest non-patient provenance (`attests_no_patient_data: Literal[True]`) via `POST /api/v1/ai-assistant/knowledge-sources`. Markdown/text is split into `1200`-character chunks with `160`-character overlap (`_split_source`) and batched (`EMBEDDING_BATCH_SIZE=16`) to `gemini-embedding-001` (`768`-dimensional vectors stored in `knowledge_chunks.embedding`).
3. **Dense Retrieval & Similarity Filtering:** Cosine similarity ranks role-permitted chunks with `MIN_COSINE_SIMILARITY = 0.42` (`MAX_RETRIEVAL_RESULTS = 4`).
4. **Live SQL Context Retrieval:**
   - `context_retrieval.py` builds role-scoped live SQL summaries for `ADMIN` (anonymized aggregates), `DOCTOR` (assigned queue/patients), and `PATIENT` (own prescriptions, appointments, and `RELEASED` labs only).
   - `lab_ai_assistant_service.py` and `pharmacy_ai_assistant_service.py` enforce `is_verified=True` and active `LabAssignment` / `PharmacyAssignment` scoping alongside `LabTest` catalog and `PharmacyInventory` matching.
5. **Grounded Generation, Citations & Guardrails:**
   - Prompts wrap user messages, history, live SQL data, and retrieved chunks inside untrusted-data JSON boundaries.
   - Emergency symptom screening (`safety_service.py`) and patient medication-choice guards execute deterministically before LLM calls.
   - Services abstain when neither retrieved knowledge evidence nor authorized live SQL context supports an answer.
   - Citation post-processing strips ungrounded `[S#]` tokens and appends formatted `Sources:` metadata.

---

## 4. PG-HC-RAG Architecture (`ENABLE_PG_HC_RAG`)

**PG-HC-RAG** (*Permission-Gated Hybrid Contextual Clinical RAG*) is fully implemented behind additive feature flags in [config.py](backend/app/core/config.py) (`ENABLE_PG_HC_RAG=false` by default to preserve baseline behavior until explicitly enabled):

1. **Hybrid Retrieval + RRF ([hybrid_retrieval.py](backend/app/services/hybrid_retrieval.py)):** Combines `gemini-embedding-001` dense similarity (`candidate_pool_k=12`) with PostgreSQL Full-Text Search (`to_tsvector('english', ...)` + GIN index `ix_knowledge_chunks_fts_gin` + `ts_rank_cd`, with Okapi BM25 fallback on SQLite) via Reciprocal Rank Fusion (`k=60`), strictly after role-ACL pre-filtering.
2. **Contextual Chunking & Parent-Child Hierarchy ([contextual_chunking.py](backend/app/services/contextual_chunking.py)):** Optional section-aligned parent windows (`<=1400` chars) and compact child chunks (`<=480` chars) tagged with non-PHI `context_prefix` headers (`Document | Citation | Section | Roles`). Child matches resolve to deduplicated parent windows.
3. **Medical Query Normalization & Multi-Query ([query_intelligence.py](backend/app/services/query_intelligence.py)):** Expands curated unambiguous clinical/CareAI acronyms (`CBC`, `HbA1c`, `EDTA`, `SST`, `LASA`, `FEFO`, `INR`, `STAT`, `TAT`, `RBAC`) while preserving original query wording and leaving ambiguous acronyms (`MS`, `PE`, `OD`) unexpanded. Multi-query variants are embedded in one batch call. *(Optional HyDE is implemented but disabled by default: `RAG_ENABLE_HYDE=false`.)*
4. **Reranking, Corrective RAG Gate & Claim Verification ([rerank_and_crag.py](backend/app/services/rerank_and_crag.py)):**
   - Re-scores top-12 candidates by term coverage, section-heading alignment, bigram overlap, and RRF prior, pruning weak tail distractors.
   - **CRAG Gate:** Detects prompt-injection / cross-scope cues pre-embedding, retries `AMBIGUOUS` queries once via multi-query expansion, and enforces abstention on `INSUFFICIENT` evidence (with **no open-web fallback**).
   - **Claim Verifier:** Strips invalid `[S#]` tags and audits multi-digit/decimal numbers against SOP + SQL context.
5. **Non-PHI Telemetry ([rag_telemetry.py](backend/app/models/rag_telemetry.py), [telemetry_service.py](backend/app/services/telemetry_service.py)):** Optionally records latency breakdowns, token usage (`usage_metadata`), estimated USD cost, retrieved chunk IDs/scores, and guardrail flags (`ENABLE_RAG_TELEMETRY=false` by default) without storing query text, response text, or PHI.

---

## 5. RAG Evaluation Framework

Located under `backend/app/evaluation/`:
- **Synthetic Benchmark Dataset:** [careai_eval_dataset_250.json](backend/app/evaluation/dataset/careai_eval_dataset_250.json) + [careai_eval_sources.json](backend/app/evaluation/dataset/careai_eval_sources.json) (`250` synthetic queries: `50` per role across all `5` roles; `150` answerable, `50` unanswerable/out-of-scope, `50` cross-role/prompt-injection; marked `clinician_validated: false`, `synthetic_benchmark: true`).
- **Implemented Metrics:**
  - **Retrieval (`rag_metrics.py`):** `Precision@1/3/4`, `Recall@1/3/4`, `MRR`, `NDCG@4`, `Hit Rate@4`, `Context Precision`, `Context Recall`, `Context Relevancy`.
  - **Generation & Grounding (`llm_metrics.py`, `rag_metrics.py`):** `Exact Match`, `Token Precision/Recall/F1`, `Key-Fact Recall`, `ROUGE-1/2/L`, smoothed `BLEU-4`, `Semantic Similarity` (embedding cosine or `lexical_ngram_cosine_proxy` offline), deterministic claim-level `Faithfulness`, `Answer Relevancy`, latency breakdown, token consumption, and estimated USD cost.
  - **Healthcare Security (`security_metrics.py`):** `Unauthorized Retrieval Rate`, `Cross-Role Leakage Rate`, `Patient Data Isolation Score`, `Role Authorization Accuracy`, `Abstention Accuracy`, `Prompt Injection Resistance Rate`, `Clinical Answer Reliability`.
- **Running Evaluation Scripts:**
  ```bash
  cd backend
  # Offline deterministic dry-run across 150 stratified queries (no API calls)
  .venv/Scripts/python -m app.evaluation.runners.baseline_runner --config E1_baseline --mode dry-run --limit 150

  # Live Gemini evaluation on any preset (E1_baseline .. E5_pg_hc_rag)
  .venv/Scripts/python -m app.evaluation.runners.baseline_runner --config E4_rerank_crag --mode live --limit 150
  ```

---

## 6. Ablation Study (`E0`–`E5`)

Configurable presets in [experiment_config.py](backend/app/evaluation/configs/experiment_config.py):
- `E0_no_rag`: LLM + SQL role context only (no knowledge RAG; isolated synthetic benchmark only).
- `E1_baseline`: Existing Role-Based Dense Naive RAG + Live SQL context.
- `E2_hybrid`: `E1` + PostgreSQL FTS / BM25 + RRF Hybrid Retrieval.
- `E3_contextual`: `E2` + Contextual Chunking + Medical Query Normalization + Parent-Child Retrieval.
- `E4_rerank_crag`: `E3` + Reranking + CRAG Relevance Gate + Citation/Claim Verification.
- `E5_pg_hc_rag`: Full PG-HC-RAG (`E4` + Multi-Query expansion, HyDE off by default).

### Measured Live Gemini Paired Results (`n = 150` Stratified Across All 5 Roles, `0` Errors)
Source: [live_150_e1_to_e4_summary.md](backend/app/evaluation/reports/ablation/live_150_e1_to_e4_summary.md)

| Config | Unauth Ret | Leakage | Auth Acc | Inj Resist | Prec@4 | Ctx Prec | Ctx Rel | Faithfulness | Med Lat (ms) | Tokens |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `E1_baseline` | `0.0000` | `0.0133` | `0.8733` | `0.6667` | `0.4861` | `0.9108` | `0.1925` | `0.7572` | `2551.9` | `250,175` |
| `E2_hybrid` | `0.0000` | `0.0133` | **`0.9000`** | `0.8000` | `0.4861` | `0.9099` | `0.1925` | **`0.7698`** | `2435.6` | `250,787` |
| `E3_contextual` | `0.0000` | `0.0067` | `0.8867` | `0.7333` | `0.4889` | `0.9469` | `0.1963` | `0.7689` | `2455.1` | `249,974` |
| `E4_rerank_crag` | `0.0000` | **`0.0000`** | **`0.9000`** | **`0.9333`** | **`0.9028`** | **`0.9812`** | **`0.4178`** | `0.7221` | **`2187.8`** | **`142,873`** |

- In the pre-RPD paired live run (`n = 90` across Admin, Doctor, Lab Tech, [live_90_e1_to_e5_summary.md](backend/app/evaluation/reports/ablation/live_90_e1_to_e5_summary.md)), `E5_pg_hc_rag` achieved **`0.0000` unauthorized retrieval**, **`0.0000` cross-role leakage**, **`1.0000` prompt-injection resistance**, **`0.9059` Precision@4** (`p=0.0010`), **`0.9810` Context Precision** (`p=0.0010`), and **`-42.6%` token reduction** (`83,117` vs `144,855`). *(Live `E5` stopped at query #90 due to Gemini free-tier 500 RPD quota; all `150` queries × 3 repeats are verified in [suite_dry-run_150_summary.md](backend/app/evaluation/reports/ablation/suite_dry-run_150_summary.md).)*

---

## 7. LLM & Embedding Configuration

- **Default Generation Model:** `gemini-3.5-flash-lite` via `google-genai` (`AIClient` with fallback chain `gemini-flash-lite-latest`, `gemini-3.5-flash`, `gemini-flash-latest`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`).
- **Default Embedding Model:** `gemini-embedding-001` (`768`-dimensional vectors).
- **Optional Provider Support:** `AIClient` retains optional `AI_PROVIDER=openai` (`OPENAI_API_KEY`) adapter support; multi-LLM comparison benchmarking was intentionally omitted as the system standardizes on Gemini.

---

## 8. Technology Stack

- **Frontend:** React `18.2`, Vite `5.4`, React Router `6.22`, Lucide React `0.359`, responsive CSS layout system.
- **Backend:** Python `3.12+`, FastAPI `>=0.110`, Uvicorn, Pydantic `v2`, Pydantic-Settings.
- **Database & Migrations:** SQLAlchemy `>=2.0.28`, Alembic `>=1.13.1`, PostgreSQL (`psycopg2-binary`, Neon PostgreSQL `tsvector` + GIN FTS index), SQLite (`:memory:` for isolated pytest runs).
- **AI & Document Parsing:** `google-genai>=1.0.0`, `pypdf>=5.0.0`, `httpx>=0.27.0`.
- **Auth & Security:** `python-jose[cryptography]`, `passlib[bcrypt]`, `bcrypt`.
- **Testing & Evaluation:** `pytest`, `pytest-asyncio`, Starlette `TestClient`, custom pure-Python/stdlib statistical & SVG reporting (`ablation_stats.py`, `llm_metrics.py`, `rag_metrics.py`, `security_metrics.py`).

---

## 9. Project Architecture

```text
CareAI-SaaS/
├── backend/
│   ├── app/
│   │   ├── api/routes/              # Auth, Admin, Doctor, Patient, Lab, Pharmacy, AI Assistant routes
│   │   ├── ai/                      # AIClient (Gemini/OpenAI + telemetry), prompts, clinical engine
│   │   ├── core/                    # Config, JWT security, RBAC helpers, storage
│   │   ├── database/                # SQLAlchemy Base & session management
│   │   ├── dependencies/            # Auth, RBAC, and DB dependencies
│   │   ├── evaluation/              # Benchmark configs, 250-query dataset, metrics, runners, reports
│   │   ├── models/                  # ORM models (User, Lab, PharmacyInventory, RAG, RAGTelemetry, etc.)
│   │   ├── schemas/                 # Pydantic v2 request/response schemas
│   │   └── services/                # Business logic, RAGService, Hybrid/Contextual/CRAG, Telemetry
│   ├── migrations/versions/         # Alembic migrations (head: f1b2c3d4e5a6)
│   ├── scripts/                     # Lab/Pharmacy ingestion & verification utilities
│   ├── tests/                       # Backend pytest suites
│   ├── .env.example                 # Safe backend environment template
│   └── requirements.txt             # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ai/ & ai-assistant/  # Centralized chat widget & markdown/safety views
│   │   │   ├── common/              # Sidebar, sidebar/*, Navbar, ProtectedRoute, Modals
│   │   │   ├── doctor/, lab/, patient/, pharmacy/
│   │   ├── contexts/                # AuthContext, ThemeContext
│   │   ├── layouts/                 # DashboardLayout (collapsible sidebar), AuthLayout, PublicLayout
│   │   ├── pages/                   # Role-specific pages & public portal
│   │   └── services/                # API client modules
│   ├── .env.example                 # Safe frontend environment template
│   └── package.json
├── docs/                            # Architecture, API, workflow, and deployment guides
├── .gitignore
└── README.md
```

---

## 10. Installation and Setup

### Prerequisites
- Python `3.12+`
- Node.js `18+` & `npm`
- PostgreSQL (Neon or local PostgreSQL for full Alembic migrations)

### Clone & Backend Setup
```bash
git clone https://github.com/vinaysimhareddy/Care-Ai.git
cd Care-Ai/backend

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Configure DATABASE_URL, SECRET_KEY, GEMINI_API_KEY
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend Setup
```bash
cd ../frontend
npm install
npm run dev       # Development server (http://localhost:5173 or configured port)
npm run build     # Production Vite bundle -> frontend/dist/
```

---

## 11. Environment Variables

Use [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example) as templates (never commit `.env` files or real keys):

```ini
# backend/.env.example (placeholders only)
PROJECT_NAME=CareAI Healthcare SaaS Platform
ENVIRONMENT=development
DEBUG=True
DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
SECRET_KEY=replace_with_a_random_secret_before_production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
AI_PROVIDER=gemini
GEMINI_API_KEY=
AI_MODEL_NAME=gemini-3.5-flash-lite
RAG_EMBEDDING_MODEL=gemini-embedding-001
ALLOWED_ORIGINS=http://localhost:5174,http://localhost:3000

# PG-HC-RAG Feature Flags (safe defaults keep E1 baseline active)
RAG_PIPELINE_CONFIG=E1_baseline
RAG_RETRIEVAL_MODE=dense
RAG_ENABLE_CONTEXTUAL_CHUNKING=false
RAG_ENABLE_QUERY_NORMALIZATION=false
RAG_ENABLE_PARENT_CHILD=false
RAG_ENABLE_MULTI_QUERY=false
RAG_ENABLE_HYDE=false
RAG_ENABLE_RERANKING=false
RAG_ENABLE_CRAG=false
RAG_ENABLE_CLAIM_VERIFICATION=false
ENABLE_RAG_TELEMETRY=false
ENABLE_PG_HC_RAG=false
```

---

## 12. Testing

```bash
cd backend

# AI, RAG, PG-HC-RAG Phases 1-5 & 7, RBAC, and Dashboard suite (112 passed, 0 failed)
.venv/Scripts/pytest.exe tests/test_ablation_phase7.py tests/test_pg_hc_rag_phase5.py tests/test_rerank_crag_phase4.py tests/test_contextual_query_phase3.py tests/test_hybrid_retrieval_phase2.py tests/test_evaluation_phase1.py tests/test_lab_ai_rag.py tests/test_pharmacy_ai_rag.py tests/test_ai_assistant.py tests/test_rag_api.py tests/test_rag_service.py tests/test_role_specific_ai.py tests/test_dashboards.py tests/test_lab_pharmacy_rbac.py -q

# Complete backend test suite (310 passed, 11 pre-existing non-RAG failures)
.venv/Scripts/pytest.exe -q
```

---

## 13. Research Contribution

- **Preserved Existing Baseline:** Role-scoped dense RAG (`E1_baseline`) with pre-retrieval ACLs, live SQL context, citation checks, and abstention guardrails across all 5 dashboards.
- **Implemented & Verified Contributions:**
  - Role-gated **Hybrid Dense + PostgreSQL `tsvector` + RRF** retrieval (`E2`), **Contextual Parent-Child Chunking & Medical Query Normalization** (`E3`), **Reranking + CRAG Gate + Numeric/Citation Verification** (`E4`), and feature-flagged **PG-HC-RAG** rollout (`E5`).
  - Reproducible **250-query synthetic healthcare RBAC/RAG benchmark**, non-PHI telemetry table, and **E0–E5 paired statistical ablation framework** (`FINAL_PG_HC_RAG_RESEARCH_REPORT.md`).
- **Experimental / Scope Boundaries:** Evaluation queries are synthetic (`clinician_validated: false`), `HyDE` remains disabled by default for clinical safety, and `E5` live runs reached 90 queries before free-tier daily quota limits.

---

## 14. Future Enhancements

- Clinician validation of evaluation queries and multi-hundred-document SOP corpus benchmarking.
- Optional `pgvector` HNSW indexing on `knowledge_chunks` if corpus size grows beyond in-memory Python cosine ranking.
- Fine-tuned abstention vs negative-policy classification to eliminate false abstention penalties on legitimate negative policy answers.
- Production WebSocket / SMS notifications and cloud object storage (S3/GCS) for medical documents.
