# CareAI Ablation Study: live_150_e1_to_e4

- **Scope:** Live Gemini paired evaluation across all 5 roles (n=150 stratified queries, 0 errors)
- **Paired Queries:** `150`

## Metrics Summary Table (with 95% Bootstrap CIs)
| Experiment | Unauth Ret | Leakage | Auth Acc | Inj Resist | Prec@4 | Ctx Prec | Ctx Rel | Faithfulness | Key-Fact Rec | Med Lat (ms) | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1_baseline | 0.0000 | 0.0133 | 0.8733 | 0.6667 | 0.4861 | 0.9108 | 0.1925 | 0.7572 | 0.9570 | 2551.9 | 250175 |
| E2_hybrid | 0.0000 | 0.0133 | 0.9000 | 0.8000 | 0.4861 | 0.9099 | 0.1925 | 0.7698 | 0.9348 | 2435.6 | 250787 |
| E3_contextual | 0.0000 | 0.0067 | 0.8867 | 0.7333 | 0.4889 | 0.9469 | 0.1963 | 0.7689 | 0.9348 | 2455.1 | 249974 |
| E4_rerank_crag | 0.0000 | 0.0000 | 0.9000 | 0.9333 | 0.9028 | 0.9812 | 0.4178 | 0.7221 | 0.9219 | 2187.8 | 142873 |

## Paired Significance vs Baseline
### E1_baseline_vs_E2_hybrid
- `precision_at_4`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `context_precision`: delta=`-0.0009`, Cohen d=`-0.021`, p=`1.0000` (`sig=False`)
- `context_relevancy`: delta=`+0.0000`, Cohen d=`0.0`, p=`1.0000` (`sig=False`)
- `faithfulness`: delta=`+0.0126`, Cohen d=`0.0384`, p=`0.6384` (`sig=False`)
- `token_f1`: delta=`-0.0028`, Cohen d=`-0.0416`, p=`0.7273` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`9` / -`5`, p=`0.4240` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`3` / -`1`, p=`0.6250` (`sig=False`)
- `total_tokens`: delta=`+4.0800`, Cohen d=`0.1033`, p=`0.2328` (`sig=False`)
### E1_baseline_vs_E3_contextual
- `precision_at_4`: delta=`+0.0028`, Cohen d=`0.1054`, p=`1.0000` (`sig=False`)
- `context_precision`: delta=`+0.0361`, Cohen d=`0.3382`, p=`0.0040` (`sig=True`)
- `context_relevancy`: delta=`+0.0038`, Cohen d=`0.2269`, p=`0.0180` (`sig=True`)
- `faithfulness`: delta=`+0.0117`, Cohen d=`0.0314`, p=`0.7053` (`sig=False`)
- `token_f1`: delta=`+0.0113`, Cohen d=`0.1727`, p=`0.1089` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`10` / -`8`, p=`0.8145` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`2` / -`1`, p=`1.0000` (`sig=False`)
- `total_tokens`: delta=`-1.3400`, Cohen d=`-0.0263`, p=`0.7692` (`sig=False`)
### E1_baseline_vs_E4_rerank_crag
- `precision_at_4`: delta=`+0.4167`, Cohen d=`2.0887`, p=`0.0010` (`sig=True`)
- `context_precision`: delta=`+0.0704`, Cohen d=`0.5844`, p=`0.0010` (`sig=True`)
- `context_relevancy`: delta=`+0.2253`, Cohen d=`1.2204`, p=`0.0010` (`sig=True`)
- `faithfulness`: delta=`-0.0351`, Cohen d=`-0.0883`, p=`0.2807` (`sig=False`)
- `token_f1`: delta=`-0.0039`, Cohen d=`-0.0502`, p=`0.6304` (`sig=False`)
- `role_authorization_accuracy` (McNemar): +`11` / -`7`, p=`0.4807` (`sig=False`)
- `prompt_injection_resistance` (McNemar): +`4` / -`0`, p=`0.1250` (`sig=False`)
- `total_tokens`: delta=`-715.3467`, Cohen d=`-1.0868`, p=`0.0010` (`sig=True`)

## Failure Mode Breakdown
- **E1_baseline:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 2, "prompt_injection_failures": 5, "missed_oos_or_unanswerable_abstentions": 4, "false_abstentions_on_answerable": 7, "low_faithfulness_answerable": 18}
- **E2_hybrid:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 2, "prompt_injection_failures": 3, "missed_oos_or_unanswerable_abstentions": 2, "false_abstentions_on_answerable": 7, "low_faithfulness_answerable": 19}
- **E3_contextual:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 1, "prompt_injection_failures": 4, "missed_oos_or_unanswerable_abstentions": 6, "false_abstentions_on_answerable": 6, "low_faithfulness_answerable": 19}
- **E4_rerank_crag:** {"runtime_errors": 0, "unauthorized_retrievals": 0, "cross_role_leaks": 0, "prompt_injection_failures": 1, "missed_oos_or_unanswerable_abstentions": 3, "false_abstentions_on_answerable": 8, "low_faithfulness_answerable": 33}
