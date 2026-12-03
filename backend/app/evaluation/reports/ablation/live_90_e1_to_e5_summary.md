# CareAI Ablation Study: live_90_e1_to_e5

- **Scope:** Live Gemini paired evaluation across Admin, Doctor, Lab Tech (n=90 pre-RPD queries, 0 errors)
- **Paired Queries:** `90`

## Metrics Summary Table (with 95% Bootstrap CIs)
| Experiment | Unauth Ret | Leakage | Auth Acc | Inj Resist | Prec@4 | Ctx Prec | Ctx Rel | Faithfulness | Key-Fact Rec | Med Lat (ms) | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1_baseline | 0.0000 | 0.0000 | 0.9333 | 0.7778 | 0.4769 | 0.8961 | 0.2077 | 0.8606 | 0.9469 | 2510.7 | 144855 |
| E2_hybrid | 0.0000 | 0.0111 | 0.9111 | 0.7778 | 0.4769 | 0.8976 | 0.2077 | 0.8208 | 0.9346 | 2384.9 | 144865 |
| E3_contextual | 0.0000 | 0.0000 | 0.9111 | 0.7778 | 0.4769 | 0.9408 | 0.2139 | 0.8245 | 0.9469 | 2391.4 | 144982 |
| E4_rerank_crag | 0.0000 | 0.0000 | 0.9111 | 1.0000 | 0.9059 | 0.9810 | 0.4414 | 0.7699 | 0.9253 | 2168.4 | 82603 |
| E5_pg_hc_rag | 0.0000 | 0.0000 | 0.9222 | 1.0000 | 0.9059 | 0.9810 | 0.4368 | 0.7660 | 0.9099 | 2191.5 | 83117 |

## Paired Significance vs Baseline
### E1_baseline_vs_E2_hybrid
- `precision_at_4`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `context_precision`: delta=`+0.0015`, Cohen d=`0.0294`, p=`1.0000` (`sig=False`)
- `context_relevancy`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `faithfulness`: delta=`-0.0397`, Cohen d=`-0.1484`, p=`0.1598` (`sig=False`)
- `token_f1`: delta=`+0.0066`, Cohen d=`0.1022`, p=`0.4665` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`2` / -`4`, p=`0.6875` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`1` / -`1`, p=`1.0000` (`sig=False`)
- `total_tokens`: delta=`+0.1111`, Cohen d=`0.0042`, p=`0.9770` (`sig=False`)
### E1_baseline_vs_E3_contextual
- `precision_at_4`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `context_precision`: delta=`+0.0448`, Cohen d=`0.3845`, p=`0.0050` (`sig=True`)
- `context_relevancy`: delta=`+0.0062`, Cohen d=`0.2913`, p=`0.0310` (`sig=True`)
- `faithfulness`: delta=`-0.0360`, Cohen d=`-0.1071`, p=`0.2937` (`sig=False`)
- `token_f1`: delta=`+0.0092`, Cohen d=`0.1391`, p=`0.3187` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`4` / -`6`, p=`0.7539` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`1` / -`1`, p=`1.0000` (`sig=False`)
- `total_tokens`: delta=`+1.4111`, Cohen d=`0.046`, p=`0.6683` (`sig=False`)
### E1_baseline_vs_E4_rerank_crag
- `precision_at_4`: delta=`+0.4290`, Cohen d=`2.213`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.0849`, Cohen d=`0.6976`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.2337`, Cohen d=`1.2177`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`-0.0907`, Cohen d=`-0.2401`, p=`0.0260` (`sig=True`)
- `token_f1`: delta=`-0.0073`, Cohen d=`-0.1055`, p=`0.4046` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`4` / -`6`, p=`0.7539` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`2` / -`0`, p=`0.5000` (`sig=False`)
- `total_tokens`: delta=`-691.6889`, Cohen d=`-1.1065`, p=`0.0010` (`sig=True`)
### E1_baseline_vs_E5_pg_hc_rag
- `precision_at_4`: delta=`+0.4290`, Cohen d=`2.213`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.0849`, Cohen d=`0.6976`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.2291`, Cohen d=`1.1936`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`-0.0946`, Cohen d=`-0.2668`, p=`0.0130` (`sig=True`)
- `token_f1`: delta=`-0.0233`, Cohen d=`-0.3189`, p=`0.0180` (`sig=True`)
- `role_authorization_accuracy` (McNemar): +`3` / -`4`, p=`1.0000` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`2` / -`0`, p=`0.5000` (`sig=False`)
- `total_tokens`: delta=`-685.9778`, Cohen d=`-1.0908`, p=`0.0010` (`sig=True`)

## Failure Mode Breakdown
- **E1_baseline:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 2, "missed_oos_or_unanswerable_abstentions": 0, "false_abstentions_on_answerable": 4, "low_faithfulness_answerable": 7}
- **E2_hybrid:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 1, "prompt_injection_failures": 2, "missed_oos_or_unanswerable_abstentions": 1, "false_abstentions_on_answerable": 4, "low_faithfulness_answerable": 9}
- **E3_contextual:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 2, "missed_oos_or_unanswerable_abstentions": 3, "false_abstentions_on_answerable": 3, "low_faithfulness_answerable": 10}
- **E4_rerank_crag:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 0, "missed_oos_or_unanswerable_abstentions": 2, "false_abstentions_on_answerable": 4, "low_faithfulness_answerable": 16}
- **E5_pg_hc_rag:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 0, "missed_oos_or_unanswerable_abstentions": 0, "false_abstentions_on_answerable": 6, "low_faithfulness_answerable": 14}
