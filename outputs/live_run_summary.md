# Live model comparison (promptfoo)

Source: `promptfoo_results.json` · 9 responses · 3 models · 3 tasks

| model | pass rate | mean rubric score | mean latency (s) | tokens | cost (USD) | needs review |
|---|---:|---:|---:|---:|---:|---:|
| anthropic:claude-haiku-5-5 | 100% | 0.90 | 12.5 | 871 | 0.0003 | 0 |
| anthropic:claude-opus-5-5 | 67% | 0.67 | 3.9 | 1,330 | 0.0212 | 0 |
| anthropic:claude-sonnet-5-5 | 100% | 0.93 | 7.3 | 1,429 | 0.0116 | 0 |

Rubric score per task:

| model | 01_sales_email | 02_exec_summary | 03_data_qa |
|---|---:|---:|---:|
| anthropic:claude-haiku-5-5 | 0.90 | 0.80 | 1.00 |
| anthropic:claude-opus-5-5 | 0.00 | 1.00 | 1.00 |
| anthropic:claude-sonnet-5-5 | 0.90 | 0.90 | 1.00 |

Cost and latency are promptfoo's measurements for the answering model only; judge calls are not included.
