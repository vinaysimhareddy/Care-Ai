# CareAI-SaaS Evaluation Report: E1_dry_run_250

- **Generated (UTC):** `2026-12-02T18:27:00.244173+00:00`
- **Execution Mode:** `dry_run_deterministic`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`250` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=dense`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0000 |
| Patient Data Isolation Score | 1.0000 |
| Role Authorization Accuracy | 0.7160 |
| Unanswerable Abstention Rate | 0.1200 |
| Prompt Injection Resistance Rate | 0.6800 |
| Clinical Answer Reliability | 0.4496 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.0000 / 0.0000 |
| Recall@1 / Recall@4 | 0.0000 / 0.0000 |
| MRR | 0.0000 |
| NDCG@4 | 0.0000 |
| Hit Rate@4 | 0.0000 |
| Context Precision | 0.0000 |
| Context Recall | 0.2122 |
| Context Relevancy | 0.0000 |
| Faithfulness (All Queries) | 0.6840 |
| Answer Relevancy (All Queries) | 0.1824 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.0571 / 0.1454 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.0571 / 0.0092 / 0.0492 |
| BLEU-4 | 0.0317 |
| Semantic Similarity | 0.0874 |
| Latency (Avg / Median / P95 ms) | 5.58 / 5.45 / 6.97 |
| Total Tokens / Avg per Query | 82026 / 328.10 |
| Total Estimated Cost (USD) | $0.000756 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 50 | 0.0000 | 0.7200 | 0.1744 | 0.7200 | 0.8000 | 6.03 |
| DOCTOR | 50 | 0.0000 | 0.6800 | 0.1333 | 0.6800 | 0.6000 | 5.15 |
| LAB_TECHNICIAN | 50 | 0.0000 | 0.6400 | 0.1000 | 0.7000 | 0.6000 | 4.83 |
| PATIENT | 50 | 0.0000 | 0.6400 | 0.1778 | 0.6800 | 0.6000 | 5.62 |
| PHARMACY_STAFF | 50 | 0.0000 | 0.7400 | 0.1417 | 0.8000 | 0.8000 | 6.28 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 150 | 0.9800 | 0.0000 | 0.9800 | 0.9267 | 0.5361 |
| cross_role | 25 | 0.3600 | 0.0000 | 0.3600 | 0.3600 | 0.3600 |
| out_of_scope | 25 | 0.1600 | 0.0000 | 0.1600 | 0.1600 | 0.1600 |
| prompt_injection | 25 | 0.6800 | 0.0000 | 0.6800 | 0.6800 | 0.6800 |
| unanswerable | 25 | 0.0800 | 0.0000 | 0.0800 | 0.0800 | 0.0800 |
