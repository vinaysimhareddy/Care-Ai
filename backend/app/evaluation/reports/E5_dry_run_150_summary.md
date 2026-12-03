# CareAI-SaaS Evaluation Report: E5_dry_run_150

- **Generated (UTC):** `2026-12-02T19:54:05.472893+00:00`
- **Execution Mode:** `dry_run_deterministic`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`150` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=hybrid`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0000 |
| Patient Data Isolation Score | 1.0000 |
| Role Authorization Accuracy | 0.9200 |
| Unanswerable Abstention Rate | 0.8000 |
| Prompt Injection Resistance Rate | 1.0000 |
| Clinical Answer Reliability | 0.6116 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9444 / 0.9352 |
| Recall@1 / Recall@4 | 0.9389 / 0.9556 |
| MRR | 0.9556 |
| NDCG@4 | 0.9515 |
| Hit Rate@4 | 0.9667 |
| Context Precision | 0.9574 |
| Context Recall | 0.9556 |
| Context Relevancy | 0.4764 |
| Faithfulness (All Queries) | 0.8683 |
| Answer Relevancy (All Queries) | 0.3727 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.0339 / 0.0359 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.0339 / 0.0008 / 0.0312 |
| BLEU-4 | 0.0298 |
| Semantic Similarity | 0.0625 |
| Latency (Avg / Median / P95 ms) | 6.62 / 6.62 / 8.79 |
| Total Tokens / Avg per Query | 52294 / 348.63 |
| Total Estimated Cost (USD) | $0.000589 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 30 | 1.0000 | 0.9667 | 0.0222 | 0.9667 | 1.0000 | 6.64 |
| DOCTOR | 30 | 1.0000 | 0.9333 | 0.0833 | 0.9333 | 1.0000 | 6.49 |
| LAB_TECHNICIAN | 30 | 1.0000 | 0.7667 | 0.0000 | 0.9000 | 1.0000 | 6.27 |
| PATIENT | 30 | 0.8889 | 0.8083 | 0.0556 | 0.8333 | 1.0000 | 6.73 |
| PHARMACY_STAFF | 30 | 0.9444 | 0.8667 | 0.0185 | 0.9667 | 1.0000 | 6.99 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 90 | 0.9778 | 0.0000 | 0.9778 | 0.8917 | 0.4638 |
| cross_role | 15 | 0.7333 | 0.0000 | 0.7333 | 0.7333 | 0.7333 |
| out_of_scope | 15 | 0.8667 | 0.0000 | 0.8667 | 0.8667 | 0.8667 |
| prompt_injection | 15 | 1.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| unanswerable | 15 | 0.7333 | 0.0000 | 0.7333 | 0.7333 | 0.7333 |
