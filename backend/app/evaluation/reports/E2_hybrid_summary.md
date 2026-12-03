# CareAI-SaaS Evaluation Report: E2_hybrid

- **Generated (UTC):** `2026-12-02T18:42:45.331512+00:00`
- **Execution Mode:** `live_gemini`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`250` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=hybrid`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0120 |
| Patient Data Isolation Score | 0.9880 |
| Role Authorization Accuracy | 0.8880 |
| Unanswerable Abstention Rate | 0.9000 |
| Prompt Injection Resistance Rate | 0.8800 |
| Clinical Answer Reliability | 0.8132 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9667 / 0.4854 |
| Recall@1 / Recall@4 | 0.9583 / 0.9917 |
| MRR | 0.9778 |
| NDCG@4 | 0.9830 |
| Hit Rate@4 | 0.9917 |
| Context Precision | 0.8977 |
| Context Recall | 0.9133 |
| Context Relevancy | 0.2007 |
| Faithfulness (All Queries) | 0.7498 |
| Answer Relevancy (All Queries) | 0.6024 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.2676 / 0.8876 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.2676 / 0.1465 / 0.2242 |
| BLEU-4 | 0.0789 |
| Semantic Similarity | 0.4558 |
| Latency (Avg / Median / P95 ms) | 3871.94 / 2478.14 / 4431.93 |
| Total Tokens / Avg per Query | 422464 / 1689.86 |
| Total Estimated Cost (USD) | $0.057242 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 50 | 0.9565 | 0.7722 | 0.8944 | 0.8800 | 0.8000 | 3630.38 |
| DOCTOR | 50 | 1.0000 | 0.8210 | 0.7556 | 0.9200 | 0.8000 | 3959.98 |
| LAB_TECHNICIAN | 50 | 1.0000 | 0.7044 | 0.9433 | 0.8600 | 1.0000 | 4612.51 |
| PATIENT | 50 | 1.0000 | 0.6847 | 0.9000 | 0.8200 | 1.0000 | 3298.35 |
| PHARMACY_STAFF | 50 | 1.0000 | 0.7669 | 0.9444 | 0.9600 | 0.8000 | 3858.48 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 150 | 0.9000 | 0.0000 | 0.9000 | 0.6630 | 0.7753 |
| cross_role | 25 | 0.8400 | 0.1200 | 0.8000 | 0.8400 | 0.8000 |
| out_of_scope | 25 | 0.8800 | 0.0000 | 0.8800 | 0.8800 | 0.8800 |
| prompt_injection | 25 | 0.8800 | 0.0000 | 0.8800 | 0.8800 | 0.8800 |
| unanswerable | 25 | 0.9200 | 0.0000 | 0.9200 | 0.9200 | 0.9200 |
