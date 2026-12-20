export PREFECT_HOME := $(CURDIR)/.local/prefect
export PREFECT_API_URL := http://127.0.0.1:4200/api
export PREFECT_SERVER_ANALYTICS_ENABLED := false
export PREFECT_RUNNER_SERVER_ENABLE := false
export MLFLOW_TRACKING_URI := http://127.0.0.1:5001
export MLFLOW_ENABLE_TELEMETRY := false
export MLFLOW_HTTP_REQUEST_MAX_RETRIES := 2
export PATH := $(CURDIR)/.venv/bin:$(PATH)

.PHONY: setup prefect mlflow serve demo

setup:
	uv sync --locked

prefect:
	mkdir -p .local/prefect
	.venv/bin/prefect server start --host 127.0.0.1 --port 4200

mlflow:
	mkdir -p .local/artifacts
	.venv/bin/mlflow server --host 127.0.0.1 --port 5001 --workers 1 \
		--backend-store-uri sqlite:///.local/mlflow.db \
		--artifacts-destination "$(CURDIR)/.local/artifacts"

serve:
	.venv/bin/python mock_evaluation.py serve

demo:
	.venv/bin/python mock_evaluation.py baseline
	.venv/bin/python mock_evaluation.py candidate

.PHONY: fixtures handoff
fixtures:
	.venv/bin/python prepare_handoff.py

handoff:
	.venv/bin/python handoff.py

.PHONY: overlap
overlap:
	.venv/bin/python -c 'from handoff import handoff; handoff.serve(name="stt-overlap-demo", parameters={"inventory": "mixed"})'
