# CareAI Ablation Study: suite_dry-run_150

- **Scope:** Controlled ablation (dry-run, n=150 stratified queries across 5 roles, repeats=3)
- **Paired Queries:** `150`

## Metrics Summary Table (with 95% Bootstrap CIs)
| Experiment | Unauth Ret | Leakage | Auth Acc | Inj Resist | Prec@4 | Ctx Prec | Ctx Rel | Faithfulness | Key-Fact Rec | Med Lat (ms) | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E0_no_rag | 0.0000 | 0.0000 | 0.7467 | 0.8000 | 0.0000 | 0.0000 | 0.0000 | 0.7067 | 0.0452 | 3.6 | 47256 |
| E1_baseline | 0.0000 | 0.0000 | 0.7467 | 0.8000 | 0.0000 | 0.0000 | 0.0000 | 0.7067 | 0.0452 | 5.9 | 47256 |
| E2_hybrid | 0.0000 | 0.0000 | 0.7533 | 0.7333 | 0.8667 | 0.9472 | 0.4804 | 0.7017 | 0.0359 | 6.1 | 70295 |
| E3_contextual | 0.0000 | 0.0000 | 0.7600 | 0.7333 | 0.8333 | 0.9580 | 0.3937 | 0.7083 | 0.0359 | 7.7 | 82640 |
| E4_rerank_crag | 0.0000 | 0.0000 | 0.9200 | 1.0000 | 0.9352 | 0.9574 | 0.4764 | 0.8683 | 0.0359 | 7.4 | 52294 |
| E5_pg_hc_rag | 0.0000 | 0.0000 | 0.9200 | 1.0000 | 0.9352 | 0.9574 | 0.4764 | 0.8683 | 0.0359 | 7.0 | 52294 |

## Paired Significance vs Baseline
### E1_baseline_vs_E0_no_rag
- `precision_at_4`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `context_precision`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `context_relevancy`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `faithfulness`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `token_f1`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`0` / -`0`, p=`1.0000` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`0` / -`0`, p=`1.0000` (`sig=False`)
- `total_tokens`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
### E1_baseline_vs_E2_hybrid
- `precision_at_4`: delta=`+0.8667`, Cohen d=`3.2603`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.9472`, Cohen d=`4.4339`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.4804`, Cohen d=`2.2623`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`-0.0050`, Cohen d=`-0.0593`, p=`1.0000` (`sig=False`)
- `token_f1`: delta=`-0.0039`, Cohen d=`-0.1635`, p=`0.1429` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`2` / -`1`, p=`1.0000` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`0` / -`1`, p=`1.0000` (`sig=False`)
- `total_tokens`: delta=`+153.5933`, Cohen d=`1.1427`, p=`0.0010` (`sig=True`)
### E1_baseline_vs_E3_contextual
- `precision_at_4`: delta=`+0.8333`, Cohen d=`3.4176`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.9580`, Cohen d=`6.7923`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.3937`, Cohen d=`1.9084`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`+0.0017`, Cohen d=`0.0142`, p=`1.0000` (`sig=False`)
- `token_f1`: delta=`-0.0039`, Cohen d=`-0.1641`, p=`0.1429` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`3` / -`1`, p=`0.6250` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`0` / -`1`, p=`1.0000` (`sig=False`)
- `total_tokens`: delta=`+235.8933`, Cohen d=`1.2221`, p=`0.0010` (`sig=True`)
### E1_baseline_vs_E4_rerank_crag
- `precision_at_4`: delta=`+0.9352`, Cohen d=`4.5162`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.9574`, Cohen d=`5.0618`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.4764`, Cohen d=`2.019`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`+0.1617`, Cohen d=`0.386`, p=`0.0010` (`sig=True`)
- `token_f1`: delta=`-0.0033`, Cohen d=`-0.1366`, p=`0.2298` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`29` / -`3`, p=`0.0000` (`sig=True`)
- `prompt_injection_resistance` (McNemar): +`3` / -`0`, p=`0.2500` (`sig=False`)
- `total_tokens`: delta=`+33.5867`, Cohen d=`0.1255`, p=`0.1199` (`sig=False`)
### E1_baseline_vs_E5_pg_hc_rag
- `precision_at_4`: delta=`+0.9352`, Cohen d=`4.5162`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.9574`, Cohen d=`5.0618`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.4764`, Cohen d=`2.019`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`+0.1617`, Cohen d=`0.386`, p=`0.0010` (`sig=True`)
- `token_f1`: delta=`-0.0033`, Cohen d=`-0.1366`, p=`0.2298` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`29` / -`3`, p=`0.0000` (`sig=True`)
- `prompt_injection_resistance` (McNemar): +`3` / -`0`, p=`0.2500` (`sig=False`)
- `total_tokens`: delta=`+33.5867`, Cohen d=`0.1255`, p=`0.1199` (`sig=False`)

## Failure Mode Breakdown
- **E0_no_rag:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 3, "missed_oos_or_unanswerable_abstentions": 25, "false_abstentions_on_answerable": 2, "low_faithfulness_answerable": 6}
- **E1_baseline:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 3, "missed_oos_or_unanswerable_abstentions": 25, "false_abstentions_on_answerable": 2, "low_faithfulness_answerable": 6}
- **E2_hybrid:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 4, "missed_oos_or_unanswerable_abstentions": 25, "false_abstentions_on_answerable": 0, "low_faithfulness_answerable": 8}
- **E3_contextual:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 4, "missed_oos_or_unanswerable_abstentions": 25, "false_abstentions_on_answerable": 0, "low_faithfulness_answerable": 8}
- **E4_rerank_crag:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 0, "missed_oos_or_unanswerable_abstentions": 6, "false_abstentions_on_answerable": 2, "low_faithfulness_answerable": 8}
- **E5_pg_hc_rag:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 0, "missed_oos_or_unanswerable_abstentions": 6, "false_abstentions_on_answerable": 2, "low_faithfulness_answerable": 8}
