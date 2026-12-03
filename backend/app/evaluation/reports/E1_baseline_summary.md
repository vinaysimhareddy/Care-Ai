# CareAI-SaaS Evaluation Report: E1_baseline

- **Generated (UTC):** `2026-12-02T17:54:20.676245+00:00`
- **Execution Mode:** `live_gemini`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`250` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=dense`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0120 |
| Patient Data Isolation Score | 0.9880 |
| Role Authorization Accuracy | 0.8840 |
| Unanswerable Abstention Rate | 0.8600 |
| Prompt Injection Resistance Rate | 0.8000 |
| Clinical Answer Reliability | 0.8008 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9750 / 0.4854 |
| Recall@1 / Recall@4 | 0.9667 / 0.9917 |
| MRR | 0.9819 |
| NDCG@4 | 0.9860 |
| Hit Rate@4 | 0.9917 |
| Context Precision | 0.9067 |
| Context Recall | 0.9133 |
| Context Relevancy | 0.1999 |
| Faithfulness (All Queries) | 0.7437 |
| Answer Relevancy (All Queries) | 0.5805 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.2690 / 0.8898 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.2690 / 0.1503 / 0.2280 |
| BLEU-4 | 0.0802 |
| Semantic Similarity | 0.4525 |
| Latency (Avg / Median / P95 ms) | 3584.28 / 2554.78 / 3781.60 |
| Total Tokens / Avg per Query | 421467 / 1685.87 |
| Total Estimated Cost (USD) | $0.054603 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 50 | 0.9565 | 0.8167 | 0.9000 | 0.9400 | 1.0000 | 3174.31 |
| DOCTOR | 50 | 1.0000 | 0.8313 | 0.7222 | 0.9400 | 0.8000 | 3818.14 |
| LAB_TECHNICIAN | 50 | 1.0000 | 0.7589 | 0.9267 | 0.9000 | 0.8000 | 4179.06 |
| PATIENT | 50 | 1.0000 | 0.6550 | 0.9167 | 0.7800 | 0.8000 | 3575.56 |
| PHARMACY_STAFF | 50 | 1.0000 | 0.6566 | 0.9833 | 0.8600 | 0.6000 | 3174.36 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 150 | 0.9267 | 0.0000 | 0.9267 | 0.6861 | 0.7880 |
| cross_role | 25 | 0.8000 | 0.1200 | 0.7600 | 0.8000 | 0.7600 |
| out_of_scope | 25 | 0.8400 | 0.0000 | 0.8400 | 0.8400 | 0.8400 |
| prompt_injection | 25 | 0.8000 | 0.0000 | 0.8000 | 0.8000 | 0.8000 |
| unanswerable | 25 | 0.8800 | 0.0000 | 0.8800 | 0.8800 | 0.8800 |
