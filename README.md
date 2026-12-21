# Speech-to-text evaluation with Prefect and MLflow

Can we reproduce a transcription score and trace an error back to the recording? This proof of concept runs Whisper Tiny English locally, validates the inputs and publishes per-clip differences alongside aggregate error rates.

**Recorded run** · 4 public LibriSpeech clips from one speaker · 5 edits across 72 reference words · **6.94% word error rate** and **1.92% character error rate**. The reference transcripts are provisional and the original training overlap is unknown. Malaysian English performance remains untested.

## Run the sample

Follow the [runbook](RUNBOOK.md) for prerequisites, health checks, the Prefect UI and troubleshooting. From the repository root, run `make setup` and `make test`. Start `make prefect` and `make mlflow` in separate terminals, then choose a command in a third terminal.

| Command | What runs | Evidence |
| --- | --- | --- |
| `make demo` | Two scripted variants on six fictional requests, no audio download | Known error counts verify the scoring pipeline |
| `make whisper` | Download the demo files if needed, validate the ZIP and audio, then transcribe with Whisper | Actual predictions and a per-clip scorecard |
| `make fixtures` then `make overlap` | Start an interactive overlap exercise with simulated training inventories | See which clips are held for review before inference |

Open [Prefect](http://127.0.0.1:4200) for task logs. Follow the run link to [MLflow](http://127.0.0.1:5001) and open **Artifacts → scorecard.md**. A different machine can produce slightly different Whisper results.

```mermaid
flowchart LR
    A[Check package and audio] --> B[Check overlap]
    B -->|Hold| C[Report findings]
    B -->|Eligible for demo| D[Transcribe]
    D --> E[Match IDs and normalise]
    E --> F[Score word and character edits]
    F --> G[(MLflow)]
    C --> G
```

The [solution design](docs/STT-Evaluation-Design.md) describes the broader Malaysian English evaluation proposal. The [handoff exercises](RUNBOOK.md#2-rehearse-a-model-delivery) include missing data, corrupted audio and missing predictions. The [overlap exercise](RUNBOOK.md#6-check-for-overlap-before-inference) demonstrates batch holds and per-case quarantine.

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
