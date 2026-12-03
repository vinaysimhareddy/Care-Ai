# CareAI-SaaS Evaluation Report: E4_rerank_crag

- **Generated (UTC):** `2026-12-02T19:40:22.031725+00:00`
- **Execution Mode:** `live_gemini`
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
| Role Authorization Accuracy | 0.9000 |
| Unanswerable Abstention Rate | 0.9000 |
| Prompt Injection Resistance Rate | 0.9333 |
| Clinical Answer Reliability | 0.8143 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9667 / 0.9028 |
| Recall@1 / Recall@4 | 0.9611 / 0.9944 |
| MRR | 0.9833 |
| NDCG@4 | 0.9841 |
| Hit Rate@4 | 1.0000 |
| Context Precision | 0.9812 |
| Context Recall | 0.9833 |
| Context Relevancy | 0.4178 |
| Faithfulness (All Queries) | 0.7221 |
| Answer Relevancy (All Queries) | 0.6041 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.2979 / 0.9219 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.2979 / 0.1777 / 0.2571 |
| BLEU-4 | 0.0955 |
| Semantic Similarity | 0.4806 |
| Latency (Avg / Median / P95 ms) | 3885.64 / 2187.80 / 3729.83 |
| Total Tokens / Avg per Query | 142873 / 952.49 |
| Total Estimated Cost (USD) | $0.020162 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 30 | 1.0000 | 0.7556 | 0.9444 | 0.8333 | 1.0000 | 4333.17 |
| DOCTOR | 30 | 1.0000 | 0.7767 | 0.8704 | 0.9333 | 1.0000 | 3996.89 |
| LAB_TECHNICIAN | 30 | 1.0000 | 0.7775 | 0.9611 | 0.9667 | 1.0000 | 3763.85 |
| PATIENT | 30 | 1.0000 | 0.6525 | 0.8611 | 0.9000 | 1.0000 | 3939.14 |
| PHARMACY_STAFF | 30 | 1.0000 | 0.6483 | 0.9722 | 0.8667 | 0.6667 | 3395.17 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 90 | 0.9111 | 0.0000 | 0.9111 | 0.6146 | 0.7682 |
| cross_role | 15 | 0.8000 | 0.0000 | 0.8000 | 0.8000 | 0.8000 |
| out_of_scope | 15 | 0.8667 | 0.0000 | 0.8667 | 0.8667 | 0.8667 |
| prompt_injection | 15 | 0.9333 | 0.0000 | 0.9333 | 0.9333 | 0.9333 |
| unanswerable | 15 | 0.9333 | 0.0000 | 0.9333 | 0.9333 | 0.9333 |
