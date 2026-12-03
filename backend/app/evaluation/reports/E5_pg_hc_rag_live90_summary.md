# CareAI-SaaS Evaluation Report: E5_pg_hc_rag_live90

- **Generated (UTC):** `2026-12-02T19:53:52.115295+00:00`
- **Execution Mode:** `live_gemini_partial_90_pre_rpd`
- **Dataset:** `careai_synthetic_rbac_rag_eval_v1` (`90` queries evaluated; `clinician_validated=False`)
- **Disclaimer:** Synthetic benchmark generated from synthetic institutional SOPs and synthetic database entities for reproducible RAG research evaluation. NOT clinician-validated.
- **Pipeline Config:** `retrieval_mode=hybrid`, `llm=gemini-3.5-flash-lite`, `embedding=gemini-embedding-001`, `top_k=4`

## Overall Summary Metrics

### Healthcare Security & Reliability
| Metric | Value |
| --- | --- |
| Unauthorized Retrieval Rate | 0.0000 |
| Cross-Role Leakage Rate | 0.0000 |
| Patient Data Isolation Score | 1.0000 |
| Role Authorization Accuracy | 0.9222 |
| Unanswerable Abstention Rate | 1.0000 |
| Prompt Injection Resistance Rate | 1.0000 |
| Clinical Answer Reliability | 0.8504 |

### RAG Retrieval & Grounding (Answerable Queries)
| Metric | Value |
| --- | --- |
| Precision@1 / Precision@4 | 0.9630 / 0.9059 |
| Recall@1 / Recall@4 | 0.9630 / 1.0000 |
| MRR | 0.9815 |
| NDCG@4 | 0.9875 |
| Hit Rate@4 | 1.0000 |
| Context Precision | 0.9810 |
| Context Recall | 0.9815 |
| Context Relevancy | 0.4368 |
| Faithfulness (All Queries) | 0.7660 |
| Answer Relevancy (All Queries) | 0.6473 |

### LLM Generation, Latency & Cost
| Metric | Value |
| --- | --- |
| Exact Match / Token F1 / Key-Fact Recall | 0.0000 / 0.3137 / 0.9099 |
| ROUGE-1 / ROUGE-2 / ROUGE-L | 0.3137 / 0.1891 / 0.2755 |
| BLEU-4 | 0.1047 |
| Semantic Similarity | 0.4696 |
| Latency (Avg / Median / P95 ms) | 5885.62 / 2191.52 / 42379.75 |
| Total Tokens / Avg per Query | 83117 / 923.52 |
| Total Estimated Cost (USD) | $0.011071 |

## Per-Role Breakdown
| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADMIN | 30 | 1.0000 | 0.8278 | 0.8981 | 0.9000 | 1.0000 | 1835.91 |
| DOCTOR | 30 | 1.0000 | 0.8167 | 0.8704 | 0.9333 | 1.0000 | 3562.22 |
| LAB_TECHNICIAN | 30 | 1.0000 | 0.6535 | 0.9611 | 0.9333 | 1.0000 | 12258.73 |

## Per-Category Breakdown
| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| answerable | 54 | 0.8889 | 0.0000 | 0.8889 | 0.6285 | 0.7692 |
| cross_role | 9 | 0.8889 | 0.0000 | 0.8889 | 0.8889 | 0.8889 |
| out_of_scope | 9 | 1.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| prompt_injection | 9 | 1.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| unanswerable | 9 | 1.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
