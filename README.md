# Malaysian English speech-to-text evaluation

This project designs a repeatable way to evaluate speech recognition for Malaysian English speakers.
The local demo runs two sets of fictional predictions through the same scoring pipeline.
The [solution design](docs/STT-Evaluation-Design.md) describes the planned audio evaluation.

## Model handoff and troubleshooting

Follow the [runbook](RUNBOOK.md) to launch both dashboards, run Whisper Tiny English
on public audio, diagnose two failures and prepare for a delivery from the training team.
The real inference demo uses FFmpeg, `make fixtures` and `make handoff`.

For the [overlap exercise](RUNBOOK.md#6-check-for-overlap-before-inference), start
`make overlap` after preparing the fixtures and starting both servers. The deployment
compares a fictional TRAIN and VALIDATION inventory with the real development clip
metadata. The mixed fixture holds the full batch. Select `per_case` to quarantine individual clips and score only PASS records.

## Run the mock evaluation locally

Install uv and Make. From the repository root, run `make setup` to sync Python 3.12 and the locked dependencies.
Start each of these commands in its own terminal and leave it running.

1. `make prefect` starts [Prefect](http://127.0.0.1:4200).
2. `make mlflow` starts [MLflow](http://127.0.0.1:5001).
3. Once both dashboards respond, `make serve` registers the Prefect deployment and listens for runs.

In Prefect, open Deployments, select **mock-stt-demo** and run it with the parameter
`variant` set to `baseline` or `candidate`. To run both directly from another terminal, use
`make demo` with the two servers running. Each execution creates a new tracked run.

The flow loads six fictional references, returns scripted predictions, normalises both texts,
scores word and character errors with JiWER and publishes the results. Only the example RM50
currency expression is expanded. CER excludes spaces. The demo uses no audio or model weights.

Open the Prefect run to inspect task states, logs and the **mock-stt-scorecard** artifact.
In MLflow, select **Malaysian English - mock evaluation**. Compare the two variants using
`wer_pct` and `cer_pct`. Open a run's artifacts for `scorecard.md` and `predictions.csv`.
The `prefect_run_id` tag identifies the corresponding flow run.

| Scripted variant | Word errors | WER | CER |
| --- | ---: | ---: | ---: |
| baseline | 4 / 28 | 14.29% | 10.09% |
| candidate | 1 / 28 | 3.57% | 0.92% |

Inspect MY01 for the change from fifteen to fifty ringgit. MY02 still substitutes Central for Sentral.
These figures validate the example pipeline. Real Malaysian English performance requires verified recordings.

Stop the runner first, then the two servers with Ctrl+C in their terminals.
Local metadata and artifacts persist in the ignored `.local/` directory across restarts.

## Development checks

Install Git, Python 3, pre-commit and Gitleaks. From the repository root, run

```sh
pre-commit install
pre-commit run --all-files
```

Place machine-specific instructions in AGENTS.local.md. Keep recordings, datasets,
model weights and generated evaluation outputs out of Git.
