#!/usr/bin/env bash
# One command for the real run (needs ANTHROPIC_API_KEY, Python deps and Node 20+):
#   make live
# Writes:
#   outputs/calibration_claude.md      rubric + Claude judge vs human grades (kappa)
#   outputs/judge_sensitivity.md       position / verbosity flips of the judge
#   outputs/promptfoo_results.json     raw promptfoo results (3 models x 3 tasks)
#   outputs/live_run_summary.md        pass rate, score, latency, tokens, cost per model
#   calibration/labels_<date>.csv      judge verdicts on the fresh responses, to label by hand
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "Set ANTHROPIC_API_KEY first." >&2
  exit 1
fi
PY="${PYTHON:-python}"
PROMPTFOO="npx -y promptfoo@0.128.0"
PROMPTFOO_PYTHON="$(command -v "$PY")"
export PROMPTFOO_PYTHON
export PROMPTFOO_DISABLE_TELEMETRY=1

echo "== 1/4 Calibration with the Claude judge"
"$PY" -m evalkit.run --judge claude

echo "== 2/4 Judge sensitivity probes"
"$PY" -m evalkit.sensitivity

echo "== 3/4 Fresh responses from 3 models, graded with the rubrics (promptfoo)"
# promptfoo exits 100 when some test cases fail; that is a result, not an error.
status=0
$PROMPTFOO eval --no-cache -o outputs/promptfoo_results.json || status=$?
if [ "$status" -ne 0 ] && [ "$status" -ne 100 ]; then
  exit "$status"
fi

echo "== 4/4 Summary and label sheet"
"$PY" -m evalkit.promptfoo_report summary outputs/promptfoo_results.json
"$PY" -m evalkit.promptfoo_report labels outputs/promptfoo_results.json

cat <<'NEXT'

Done. Next:
  1. Open the newest calibration/labels_*.csv, hide the judge_pass column, and
     fill human_pass with 1/0 for each row (your own judgment).
  2. python -m evalkit.agreement calibration/labels_<date>.csv   -> outputs/agreement_fresh.md
  3. npx promptfoo@0.128.0 view   (screenshot the comparison into docs/)
  4. Commit outputs/, calibration/ and the screenshot.
NEXT
