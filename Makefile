PYTHON ?= python
PROMPTFOO ?= npx -y promptfoo@0.128.0

.PHONY: install test offline smoke live

install:  ## dev dependencies
	$(PYTHON) -m pip install -r requirements-dev.txt

test:     ## unit tests
	$(PYTHON) -m pytest -q

offline:  ## calibration report without an API key
	$(PYTHON) -m evalkit.run

smoke:    ## keyless promptfoo wiring check (echo provider + offline judge)
	EVAL_JUDGE=offline PROMPTFOO_PYTHON=$$(command -v $(PYTHON)) PROMPTFOO_DISABLE_TELEMETRY=1 \
	PROMPTFOO_FAILED_TEST_EXIT_CODE=0 \
	  $(PROMPTFOO) eval -c ci/promptfoo-smoke.yaml --no-cache --no-write -o /tmp/promptfoo-smoke.json
	$(PYTHON) ci/check_smoke.py /tmp/promptfoo-smoke.json

live:     ## real run with Claude models (needs ANTHROPIC_API_KEY)
	PYTHON=$(PYTHON) ./scripts/live_run.sh
