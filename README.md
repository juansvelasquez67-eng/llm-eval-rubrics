# llm-eval-rubrics

**Weighted rubrics to grade LLM answers on everyday business tasks: deterministic checks first, an LLM judge only where judgment is needed, and a calibration step against human grades.**

Choosing a model, a prompt or an agent for a business workflow comes down to one question: *is the output good enough to send?* This repo answers it with rubrics a team can read, version and audit.

## How a response is scored

```
response ──► code checks (exact, free)            ──┐
             · numbers must exist in the source     │
             · word limit, banned hype, CTA, format ├─► weighted score ─► grade band ─► compare with human grade
         ──► LLM judge (one binary criterion/call) ──┘     (gate criteria zero the score)
             · personalization, tone, causal claims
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

Honest note: the offline run replaces the LLM judge with keyword hints that were tuned on these same examples, so its 9/9 agreement only proves the pipeline works end to end. The real calibration is `--judge claude`, and then on fresh responses.

## Run

```bash
python -m evalkit.run                       # offline, no API key
python -m pytest -q                         # 7 tests
pip install anthropic && export ANTHROPIC_API_KEY=...
python -m evalkit.run --judge claude        # LLM judge on the judgment criteria
npx promptfoo@latest eval                   # compare live models with these rubrics
```

Add a task: drop a JSON in `tasks/` with `prompt`, `context`, `rubric` and a few graded `calibration_responses`. Add a rubric in `rubrics/`. Guidelines: [docs/writing-good-rubrics.md](docs/writing-good-rubrics.md).

## Credits

- [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) (MIT) runs the multi-model comparison; `promptfoo_assert.py` plugs these rubrics into it.
- Weighted-rubric and binary-criterion ideas follow the approach of [paper-instruments/rubric](https://github.com/paper-instruments/rubric) (MIT). No code copied.

## About

Built by Juan Sebastián Velásquez, data analyst who evaluates and compares LLM tools and builds agents for business teams. MIT license.
