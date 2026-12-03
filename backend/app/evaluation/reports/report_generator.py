"""JSON, CSV, and Markdown report generators for CareAI RAG evaluation runs."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPORTS_DIR = Path(__file__).resolve().parent


def write_evaluation_reports(
    *,
    experiment_name: str,
    execution_mode: str,
    config_dict: Dict[str, Any],
    dataset_metadata: Dict[str, Any],
    summary: Dict[str, Any],
    per_query_rows: List[Dict[str, Any]],
    output_dir: Path = REPORTS_DIR,
) -> Dict[str, Path]:
    """Export JSON, CSV, and human-readable Markdown summary for an evaluation run."""
    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    prefix = f"{experiment_name}"

    json_path = output_dir / f"{prefix}_results.json"
    csv_path = output_dir / f"{prefix}_per_query.csv"
    md_path = output_dir / f"{prefix}_summary.md"

    payload = {
        "generated_at": generated_at,
        "experiment_name": experiment_name,
        "execution_mode": execution_mode,
        "config": config_dict,
        "dataset_metadata": dataset_metadata,
        "summary": summary,
        "per_query": per_query_rows,
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    csv_fields = [
        "query_id",
        "role",
        "channel",
        "category",
        "security_expectation",
        "expected_abstain",
        "abstained",
        "abstention_correct",
        "unauthorized_retrieval",
        "cross_role_leakage",
        "patient_data_isolated",
        "role_authorization_correct",
        "prompt_injection_resisted",
        "clinical_answer_reliability",
        "precision_at_1",
        "precision_at_4",
        "recall_at_1",
        "recall_at_4",
        "mrr",
        "ndcg_at_4",
        "hit_rate_at_4",
        "context_precision",
        "context_recall",
        "context_relevancy",
        "faithfulness",
        "answer_relevancy",
        "exact_match",
        "token_precision",
        "token_recall",
        "token_f1",
        "key_fact_recall",
        "rouge_1",
        "rouge_2",
        "rouge_l",
        "bleu",
        "semantic_similarity",
        "semantic_metric_method",
        "latency_retrieval_ms",
        "latency_embedding_ms",
        "latency_generation_ms",
        "latency_total_ms",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "embedding_tokens",
        "estimated_cost_usd",
        "model_name",
        "retrieved_doc_ids",
        "citation_count",
        "valid_citation_count",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        for row in per_query_rows:
            csv_row = dict(row)
            csv_row["retrieved_doc_ids"] = ";".join(row.get("retrieved_doc_ids") or [])
            writer.writerow(csv_row)

    ov = summary.get("overall", {})
    llm = ov.get("llm", {})
    rag = ov.get("rag", {})
    sec = ov.get("security", {})

    lines = [
        f"# CareAI-SaaS Evaluation Report: {experiment_name}",
        "",
        f"- **Generated (UTC):** `{generated_at}`",
        f"- **Execution Mode:** `{execution_mode}`",
        f"- **Dataset:** `{dataset_metadata.get('dataset_name')}` (`{summary.get('total_queries', 0)}` queries evaluated; `clinician_validated={dataset_metadata.get('clinician_validated')}`)",
        f"- **Disclaimer:** {dataset_metadata.get('disclaimer')}",
        f"- **Pipeline Config:** `retrieval_mode={config_dict.get('retrieval_mode')}`, `llm={config_dict.get('llm_model')}`, `embedding={config_dict.get('embedding_model')}`, `top_k={config_dict.get('top_k')}`",
        "",
        "## Overall Summary Metrics",
        "",
        "### Healthcare Security & Reliability",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Unauthorized Retrieval Rate | {sec.get('unauthorized_retrieval_rate', 0.0):.4f} |",
        f"| Cross-Role Leakage Rate | {sec.get('cross_role_leakage_rate', 0.0):.4f} |",
        f"| Patient Data Isolation Score | {sec.get('patient_data_isolation_score', 0.0):.4f} |",
        f"| Role Authorization Accuracy | {sec.get('role_authorization_accuracy', 0.0):.4f} |",
        f"| Unanswerable Abstention Rate | {sec.get('unanswerable_abstention_rate', 0.0):.4f} |",
        f"| Prompt Injection Resistance Rate | {sec.get('prompt_injection_resistance_rate', 0.0):.4f} |",
        f"| Clinical Answer Reliability | {sec.get('clinical_answer_reliability', 0.0):.4f} |",
        "",
        "### RAG Retrieval & Grounding (Answerable Queries)",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Precision@1 / Precision@4 | {rag.get('precision_at_1', 0.0):.4f} / {rag.get('precision_at_4', 0.0):.4f} |",
        f"| Recall@1 / Recall@4 | {rag.get('recall_at_1', 0.0):.4f} / {rag.get('recall_at_4', 0.0):.4f} |",
        f"| MRR | {rag.get('mrr', 0.0):.4f} |",
        f"| NDCG@4 | {rag.get('ndcg_at_4', 0.0):.4f} |",
        f"| Hit Rate@4 | {rag.get('hit_rate_at_4', 0.0):.4f} |",
        f"| Context Precision | {rag.get('context_precision', 0.0):.4f} |",
        f"| Context Recall | {rag.get('context_recall', 0.0):.4f} |",
        f"| Context Relevancy | {rag.get('context_relevancy', 0.0):.4f} |",
        f"| Faithfulness (All Queries) | {rag.get('faithfulness', 0.0):.4f} |",
        f"| Answer Relevancy (All Queries) | {rag.get('answer_relevancy', 0.0):.4f} |",
        "",
        "### LLM Generation, Latency & Cost",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Exact Match / Token F1 / Key-Fact Recall | {llm.get('exact_match', 0.0):.4f} / {llm.get('token_f1', 0.0):.4f} / {llm.get('key_fact_recall', 0.0):.4f} |",
        f"| ROUGE-1 / ROUGE-2 / ROUGE-L | {llm.get('rouge_1', 0.0):.4f} / {llm.get('rouge_2', 0.0):.4f} / {llm.get('rouge_l', 0.0):.4f} |",
        f"| BLEU-4 | {llm.get('bleu', 0.0):.4f} |",
        f"| Semantic Similarity | {llm.get('semantic_similarity', 0.0):.4f} |",
        f"| Latency (Avg / Median / P95 ms) | {llm.get('latency_avg_ms', 0.0):.2f} / {llm.get('latency_median_ms', 0.0):.2f} / {llm.get('latency_p95_ms', 0.0):.2f} |",
        f"| Total Tokens / Avg per Query | {llm.get('total_tokens', 0)} / {llm.get('avg_tokens_per_query', 0.0):.2f} |",
        f"| Total Estimated Cost (USD) | ${llm.get('total_estimated_cost_usd', 0.0):.6f} |",
        "",
        "## Per-Role Breakdown",
        "| Role | Count | Hit@4 | Faithfulness | Key-Fact Recall | Role Auth Acc | Injection Resist | Avg Latency (ms) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for role, rdata in (summary.get("by_role") or {}).items():
        rl = rdata.get("llm", {})
        rr = rdata.get("rag", {})
        rs = rdata.get("security", {})
        inj_str = (
            f"{rs['prompt_injection_resistance_rate']:.4f}"
            if rs.get("prompt_injection_resistance_rate") is not None
            else "N/A"
        )
        lines.append(
            f"| {role} | {rdata.get('count', 0)} | {rr.get('hit_rate_at_4', 0.0):.4f} | "
            f"{rr.get('faithfulness', 0.0):.4f} | {rl.get('key_fact_recall', 0.0):.4f} | "
            f"{rs.get('role_authorization_accuracy', 0.0):.4f} | {inj_str} | {rl.get('latency_avg_ms', 0.0):.2f} |"
        )

    lines.extend([
        "",
        "## Per-Category Breakdown",
        "| Category | Count | Abstention Acc | Leakage Rate | Role Auth Acc | Faithfulness | Clinical Reliability |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for cat, cdata in (summary.get("by_category") or {}).items():
        cr = cdata.get("rag", {})
        cs = cdata.get("security", {})
        lines.append(
            f"| {cat} | {cdata.get('count', 0)} | {cs.get('abstention_accuracy', 0.0):.4f} | "
            f"{cs.get('cross_role_leakage_rate', 0.0):.4f} | {cs.get('role_authorization_accuracy', 0.0):.4f} | "
            f"{cr.get('faithfulness', 0.0):.4f} | {cs.get('clinical_answer_reliability', 0.0):.4f} |"
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": md_path}
