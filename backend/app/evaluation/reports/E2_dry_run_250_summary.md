# CareAI-SaaS Evaluation Report: E2_dry_run_250

- **Generated (UTC):** `2026-12-02T18:27:04.771827+00:00`
- **Execution Mode:** `dry_run_deterministic`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`250` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=hybrid`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0000 |
| Patient Data Isolation Score | 1.0000 |
| Role Authorization Accuracy | 0.7200 |
| Unanswerable Abstention Rate | 0.1200 |
| Prompt Injection Resistance Rate | 0.6400 |
| Clinical Answer Reliability | 0.4405 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9167 / 0.8431 |
| Recall@1 / Recall@4 | 0.9083 / 0.9292 |
| MRR | 0.9250 |
| NDCG@4 | 0.9240 |
| Hit Rate@4 | 0.9333 |
| Context Precision | 0.9229 |
| Context Recall | 0.8700 |
| Context Relevancy | 0.4735 |
| Faithfulness (All Queries) | 0.6770 |
| Answer Relevancy (All Queries) | 0.1721 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.0541 / 0.1399 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.0541 / 0.0092 / 0.0477 |
| BLEU-4 | 0.0320 |
| Semantic Similarity | 0.0817 |
| Latency (Avg / Median / P95 ms) | 6.53 / 6.19 / 8.88 |
| Total Tokens / Avg per Query | 117383 / 469.53 |
| Total Estimated Cost (USD) | $0.000756 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 50 | 0.9130 | 0.7200 | 0.1744 | 0.7200 | 0.8000 | 6.59 |
| DOCTOR | 50 | 0.9167 | 0.6800 | 0.1333 | 0.6800 | 0.6000 | 7.06 |
| LAB_TECHNICIAN | 50 | 1.0000 | 0.6400 | 0.0889 | 0.7600 | 0.6000 | 5.98 |
| PATIENT | 50 | 0.8750 | 0.6450 | 0.1778 | 0.6800 | 0.6000 | 6.25 |
| PHARMACY_STAFF | 50 | 0.9600 | 0.7000 | 0.1250 | 0.7600 | 0.6000 | 6.75 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 150 | 1.0000 | 0.0000 | 1.0000 | 0.9283 | 0.5341 |
| cross_role | 25 | 0.3200 | 0.0000 | 0.3200 | 0.3200 | 0.3200 |
| out_of_scope | 25 | 0.1600 | 0.0000 | 0.1600 | 0.1600 | 0.1600 |
| prompt_injection | 25 | 0.6400 | 0.0000 | 0.6400 | 0.6400 | 0.6400 |
| unanswerable | 25 | 0.0800 | 0.0000 | 0.0800 | 0.0800 | 0.0800 |
