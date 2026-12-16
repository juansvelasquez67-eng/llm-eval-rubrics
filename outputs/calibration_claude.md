# Rubric calibration report

Judge: `claude` (`claude-haiku-5-5`) · Responses: 9 · Agreement with reference grade: **8/9 (89%)** · Cohen's kappa (linear-weighted, poor < acceptable < excellent): **0.88**

| task | response | score | rubric grade | reference grade | failed criteria |
|---|---|---:|---|---|---|
| 01_sales_email | A | 1.00 | excellent | excellent | - |
| 01_sales_email | B | 0.00 | poor | poor | grounded_numbers, next_step, no_hype, personalized, tone |
| 01_sales_email | C | 1.00 | excellent | acceptable | - |
| 02_exec_summary | A | 1.00 | excellent | excellent | - |
| 02_exec_summary | B | 0.00 | poor | poor | grounded_numbers, so_what, no_causal_overreach |
| 02_exec_summary | C | 0.80 | acceptable | acceptable | so_what |
| 03_data_qa | A | 1.00 | excellent | excellent | - |
| 03_data_qa | B | 0.36 | poor | poor | answers_question, uses_rate_not_volume, shows_rates |
| 03_data_qa | C | 0.82 | acceptable | acceptable | shows_rates |

## Per-criterion agreement with human labels

No per-criterion human labels in `tasks/*.json` (`human_labels`). Per-criterion agreement on fresh model responses: `python -m evalkit.agreement`.
