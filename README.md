# llm-eval-rubrics

[![CI](https://github.com/juansvelasquez67-eng/llm-eval-rubrics/actions/workflows/ci.yml/badge.svg)](https://github.com/juansvelasquez67-eng/llm-eval-rubrics/actions/workflows/ci.yml)

**Weighted rubrics to grade LLM answers on everyday business tasks: deterministic checks first, an LLM judge only where judgment is needed, and a calibration step against human grades.**

Choosing a model, a prompt or an agent for a business workflow comes down to one question: *is the output good enough to send?* This repo answers it with rubrics a team can read, version and audit.

## How a response is scored

```
response ──► code checks (exact, free)            ──┐
             · numbers must exist in the source     │
             · word limit, banned hype, CTA, format ├─► weighted score ─► grade band ─► compare with human grade
         ──► LLM judge (one binary criterion/call) ──┘     (gate criteria zero the score)
             · personalization, tone, causal claims
             · judge error (API failure, refusal, truncation) ≠ fail:
               left out of the score and flagged for human review
```

| Task | What "good" means | Example of a gate |
|---|---|---|
| [Sales follow-up email](tasks/01_sales_email.json) | personalized to the trigger event, short, one next step, no hype | invented metric ("300% more pipeline") |
| [Executive summary](tasks/02_exec_summary.json) | biggest change first, a so-what, no causal overreach | made-up cause or revenue impact |
| [Data Q&A](tasks/03_data_qa.json) | answers the question, compares rates not volumes, shows the math | numbers not in the table |

The grounding check accepts figures an analyst can derive from two numbers in the same line or sentence of the source (share 66 / 600 = 11%, difference 4.8% − 3.1% = +1.7 pts, relative change 1,240 vs 1,310 = −5.3%, ratio 380 / 150 = 2.5x), ignores years and ordinals, and rejects anything else. Restricting pairs to one clause stops unrelated numbers from combining into a fake figure (a "20-minute call" and "5 minutes" would otherwise make "300%").

## Calibration

Each task ships three hand-written reference responses (excellent, acceptable, poor) graded by me. They are **not outputs from real models**; they exist to test whether the rubric agrees with a human. Results: [`outputs/calibration_offline.md`](outputs/calibration_offline.md).

| task | response | score | rubric grade | human grade | failed criteria |
|---|---|---:|---|---|---|
| sales email | B | 0.00 | poor | poor | grounded_numbers (gate), next_step, no_hype, personalized, tone |
| sales email | C | 0.70 | acceptable | acceptable | personalized, tone |
| exec summary | C | 0.60 | acceptable | acceptable | so_what, no_causal_overreach |
| data Q&A | B | 0.36 | poor | poor | answers_question, uses_rate_not_volume, shows_rates |

Honest note: the offline run replaces the LLM judge with keyword hints that were tuned on these same examples, so its 9/9 agreement (Cohen's kappa 1.00) only proves the pipeline works end to end. The real calibration is `--judge claude`, and then on fresh responses.

### How agreement is measured

Raw agreement flatters a lazy judge: if a human passes 90% of answers, a judge that always says "pass" agrees 90% of the time. The reports therefore add **Cohen's kappa** (agreement corrected for chance; 0 = chance, 1 = perfect), linear-weighted on grade bands so *excellent vs acceptable* costs less than *excellent vs poor*, and **per criterion** on fresh model responses, which shows *which* criterion the judge reads differently from a human ([`evalkit/agreement.py`](evalkit/agreement.py)). A sensitivity probe ([`evalkit/sensitivity.py`](evalkit/sensitivity.py)) checks that verdicts do not flip when the response moves to the top of the judge prompt or is padded with content-free text (length bias).

## Status of the live run

Everything above runs offline and in CI. **No run against real models has been published yet.** One command does it:

```bash
pip install -r requirements.txt && export ANTHROPIC_API_KEY=...
make live      # needs Node 20+ for promptfoo
```

It writes `outputs/calibration_claude.md` (Claude judge vs the human grades, with kappa), `outputs/judge_sensitivity.md`, `outputs/live_run_summary.md` (Claude Haiku, Sonnet and Opus 5.5 on the three tasks: pass rate, rubric score, latency, tokens, cost) and `calibration/labels_<date>.csv`, the judge's verdicts on those fresh responses. Fill its `human_pass` column without looking at `judge_pass`, then `python -m evalkit.agreement calibration/labels_<date>.csv` gives per-criterion agreement and kappa. Results will be linked here once run.

## Run

```bash
pip install -r requirements-dev.txt         # anthropic (pinned <3), pytest, jsonschema
make test                                   # unit tests: checks, judge with a fake client, kappa, rubric schema
make offline                                # calibration report, no API key
make smoke                                  # promptfoo end to end with an echo model + offline judge, no API key

export ANTHROPIC_API_KEY=...
python -m evalkit.run --judge claude        # Claude judge (default claude-haiku-5-5; JUDGE_MODEL or --judge-model to change)
make live                                   # full live run, see above
```

The Claude judge uses the official `anthropic` SDK with structured outputs (a `{pass, reason}` JSON schema), reads only `text` blocks, treats `stop_reason` `max_tokens`/`refusal` as an error for review, and sends no sampling parameters.

Add a task: drop a JSON in `tasks/` with `prompt`, `context`, `rubric` and a few graded `calibration_responses` (optionally `human_labels` per criterion). promptfoo picks it up automatically through [`promptfoo_tests.py`](promptfoo_tests.py). Add a rubric in `rubrics/`; tests validate it against [`evalkit/rubric.schema.json`](evalkit/rubric.schema.json). Guidelines: [docs/writing-good-rubrics.md](docs/writing-good-rubrics.md).

## Credits

- [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) (MIT) runs the multi-model comparison; `promptfoo_assert.py` plugs these rubrics into it (per-criterion named scores) and `promptfoo_tests.py` uses its Python test-generator hook so tasks live in one place. Used as a tool, no code copied.
- Cohen's kappa and the Landis & Koch reading of it are the standard inter-rater agreement statistics; the position and verbosity probes follow known LLM-as-a-judge biases (Zheng et al., 2023, *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*).
- Weighted-rubric and binary-criterion ideas follow the approach of [paper-instruments/rubric](https://github.com/paper-instruments/rubric) (MIT). No code copied.

## About

Built by Juan Sebastián Velásquez, data analyst who evaluates and compares LLM tools and builds agents for business teams. MIT license.
