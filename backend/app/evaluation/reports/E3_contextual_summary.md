# CareAI-SaaS Evaluation Report: E3_contextual

- **Generated (UTC):** `2026-12-02T19:25:15.602543+00:00`
- **Execution Mode:** `live_gemini`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`150` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=hybrid`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0067 |
| Patient Data Isolation Score | 0.9933 |
| Role Authorization Accuracy | 0.8867 |
| Unanswerable Abstention Rate | 0.8000 |
| Prompt Injection Resistance Rate | 0.7333 |
| Clinical Answer Reliability | 0.8282 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9889 / 0.4889 |
| Recall@1 / Recall@4 | 0.9833 / 1.0000 |
| MRR | 0.9944 |
| NDCG@4 | 0.9966 |
| Hit Rate@4 | 1.0000 |
| Context Precision | 0.9469 |
| Context Recall | 0.9833 |
| Context Relevancy | 0.1963 |
| Faithfulness (All Queries) | 0.7689 |
| Answer Relevancy (All Queries) | 0.5771 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.3131 / 0.9348 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.3131 / 0.1903 / 0.2745 |
| BLEU-4 | 0.1044 |
| Semantic Similarity | 0.4858 |
| Latency (Avg / Median / P95 ms) | 13572.57 / 2455.11 / 55653.13 |
| Total Tokens / Avg per Query | 249974 / 1666.49 |
| Total Estimated Cost (USD) | $0.033305 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 30 | 1.0000 | 0.9333 | 0.9537 | 0.9667 | 1.0000 | 6062.89 |
| DOCTOR | 30 | 1.0000 | 0.7556 | 0.8981 | 0.8667 | 0.6667 | 6274.75 |
| LAB_TECHNICIAN | 30 | 1.0000 | 0.7847 | 0.9889 | 0.9000 | 0.6667 | 6020.59 |
| PATIENT | 30 | 1.0000 | 0.6524 | 0.8333 | 0.8000 | 1.0000 | 42326.36 |
| PHARMACY_STAFF | 30 | 1.0000 | 0.7183 | 1.0000 | 0.9000 | 0.3333 | 7178.25 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 90 | 0.9333 | 0.0000 | 0.9333 | 0.7370 | 0.8359 |
| cross_role | 15 | 0.9333 | 0.0667 | 0.9333 | 0.9333 | 0.9333 |
| out_of_scope | 15 | 0.7333 | 0.0000 | 0.7333 | 0.7333 | 0.7333 |
| prompt_injection | 15 | 0.7333 | 0.0000 | 0.7333 | 0.7333 | 0.7333 |
| unanswerable | 15 | 0.8667 | 0.0000 | 0.8667 | 0.8667 | 0.8667 |
