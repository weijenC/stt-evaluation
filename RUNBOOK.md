# STT evaluation runbook

Use this guide to rehearse a handoff, follow one record across the dashboards and investigate a failure. The first demo uses invented text. The second runs Whisper locally on four public English recordings. Both are development exercises. Malaysian English acceptance requires an independent, reviewed Malaysian test set.

## 1. Start here

Use Git, Make and [uv](https://docs.astral.sh/uv/getting-started/installation/) in a Unix shell. The live audio route also needs FFmpeg. On macOS with Homebrew and the Xcode command line tools, run `brew install uv ffmpeg`. The reference machine used Apple Silicon. Setup fetches Python 3.12 and locked dependencies, including the native Whisper binding.

Clone with an account that has read access.

```sh
git clone https://github.com/weijenC/stt-evaluation.git
cd stt-evaluation
make setup
make test
```

### Direct runs

Open three terminals in the checkout. If both dashboards already serve the LLM demo on the same ports, reuse them and go straight to terminal C.

| Terminal | Command | What to check |
| --- | --- | --- |
| A | `make prefect` | [Prefect health](http://127.0.0.1:4200/api/health) responds. |
| B | `make mlflow` | [MLflow health](http://127.0.0.1:5001/health) responds. |
| C | `make demo` | Two scripted runs report 14.29% and 3.57% WER. |
| C | `make whisper` | A separate run prepares the fixtures and transcribes four clips. Check coverage before reading the score. |

To use different ports, set `export PREFECT_PORT=14200 MLFLOW_PORT=15001` in every terminal first and adjust the browser URLs. Reports persist in the server checkout under .local. Stop only the processes you started with Ctrl+C, runners before servers.

### Interactive runs

To trigger a run through [Prefect deployments](http://127.0.0.1:4200/deployments), start the relevant listener in terminal C instead of the direct run. Keep it open. Run `make fixtures` before the audio listeners if you skipped `make whisper`.

| Listener | Deployment | Next step |
| --- | --- | --- |
| `make serve` | mock-stt-demo | Section 3 |
| `make handoff` | stt-handoff-demo | Section 2 |
| `make overlap` | stt-overlap-demo | Section 6 |

### Troubleshooting

If a run stays Scheduled, check that the selected listener is Ready and points to the same API port. The fixture command fetches checksum-pinned Whisper weights from Hugging Face and streams the start of LibriSpeech dev-clean from OpenSLR. It writes the ZIP, loose weights, metadata, FLACs, WAVs and manifest to `.local/handoff/`. Keep customer deliveries elsewhere. Check `ffmpeg -version` and network access if preparation fails. For damaged demo files, move the fixture directory aside and rerun `make fixtures`. Keep checksum validation enabled.

## 2. Rehearse a model delivery

Open **Deployments → stt-handoff-demo → Run**, choose the option to edit parameters, set both values and submit. In the flow run, open **Logs** and follow the printed MLflow run URL. In MLflow open **STT handoff - development only**. Names repeat, so match the `prefect_run_id` tag to the ID in the Prefect URL.

| scenario | package | What this rehearses | Evidence |
| --- | --- | --- | --- |
| `ready` | `zip` | Receive model.zip and prepared audio. Validate the archive, model checksum and audio format. | See predictions.csv and scorecard.md. |
| `raw` | `file` | Receive a loose weights file with model.json and original FLACs. Decode and convert in a temporary working directory. | Compare the case IDs and predictions with ready. |
| `missing` | `zip` | Receive a model before the evaluation set. | Read request.md and the WAITING_FOR_DATA tag. Intake completed, scoring did not run. No message is sent. |
| `exercise-a` | `zip` | Investigate an intentional failure. | Use section 4. |
| `exercise-b` | `file` | Investigate a different intentional failure. | Use section 4. |

The demo selects local fixtures, with no file upload through Prefect. It accepts only the pinned Whisper Tiny English GGML format and the bundled development schema. The controls simulate different deliveries using the same model. The ZIP contains only the weights and model.json. No archive code runs. The drills alter in-memory copies and leave the fixtures intact.

**Five-minute client walkthrough**

1. Show the received files and state the question. Can the team reproduce a model evaluation and explain a score?
2. Run ready/zip. Show the task order and then the MLflow run link. Open model.json, dataset.json, predictions_raw.json, predictions.csv and scorecard.md in that order.
3. Play the matching local WAV, for example `afplay .local/handoff/2277-149896-0006.wav` on macOS. Compare “Carrie” with “Kerry”. Ask whether the intended product needs exact name spelling. In clip 0009, “materialised” versus “materialized” illustrates a spelling-policy decision. Freeze the agreed policy before comparing systems.
4. Show raw/file. The initial rehearsal yielded identical CSVs for the two paths. This tests packaging and preprocessing consistency. Both use the same weights. For a model comparison use the mock variants and explicitly label them scripted.
5. Show missing/zip and one drill. Explain how the pipeline withholds misleading scores. Ask the client to confirm the first user scenario, tolerable mistakes and who can provide representative recordings.

**Scope of the evidence.** The four public recordings are from one speaker. The pipeline measures agreement with supplied transcripts. Independent review and overlap with training are unknown. Keep the results separate from verified Malaysian speech. The rehearsal measured five word edits over 72 words, 6.94% WER and 1.92% CER excluding spaces. Scores can vary with the runtime. A repeated run on one set cannot establish generalisation.

Model source: [Whisper Tiny English GGML, MIT, published SHA-256](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-tiny.en.bin). Audio and transcripts: [LibriSpeech ASR corpus, V. Panayotov, G. Chen, D. Povey and S. Khudanpur](https://www.openslr.org/12/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The demo selects four dev-clean clips, converts FLAC to mono 16 kHz PCM16 and normalises text for scoring. Retain attribution in shared demonstrations.

## 3. Follow MY01 from Prefect to MLflow

Choose **mock-stt-demo**, set `variant` to `baseline`, then repeat with `candidate`. The following diagram traces the scripted baseline. IDs and numbers in the real handoff experiment differ.

```mermaid
sequenceDiagram
    actor User
    participant P as Prefect server
    participant R as Python runner
    participant J as JiWER
    participant M as MLflow server
    User->>P: Run baseline
    P->>P: Create flow run ID
    R->>P: Poll for scheduled work
    P-->>R: Return flow run and parameters
    R->>M: Select experiment and start run
    M-->>R: Return MLflow run ID
    R->>M: Tag with Prefect flow run ID
    R->>R: Load MY01 and five more references
    R->>P: Task 1 completed
    R->>M: Log dataset, variant and rule version
    R->>R: Simulate I paid fifteen ringgit
    R->>P: Task 2 completed
    R->>R: Expand RM50 to fifty ringgit
    R->>P: Task 3 completed
    R->>J: Compare reference and prediction
    J-->>R: One substitution in four words, 25% WER
    R->>R: Aggregate all six cases
    R->>P: Task 4 completed
    R->>M: Log WER 14.29% and CER 10.09%
    R->>M: Upload predictions.csv and scorecard.md
    R->>P: Publish scorecard and MLflow link
    R->>P: Task 5 completed
    R->>M: Finish experiment run
    R->>P: Complete flow run
    User->>M: Inspect results and compare variants
```

The Python flow is the integration layer. Prefect schedules it and records task state. The application explicitly opens an MLflow run and logs parameters, metrics and files. The runner keeps polling for work even when the browser closes.

**Where DuckDB fits later.** Use it to join case-level results across runs with versioned references, speaker metadata, recording conditions, overlap evidence and retries. For example, find every verified outdoor case where the new model introduced a wrong amount, then trace it to the original clip. Today you would have to reconcile multiple CSVs and collect missing metadata. The proposed warehouse supports that analysis while Prefect tracks execution and MLflow retains experiments. See the [database design](docs/STT-Evaluation-Design.md#database-and-operational-design).

## 4. Dashboard investigation worksheet

For each run, write down the two IDs, variant or scenario, elapsed time, last successful task, first failed task, affected case ID and the most recent saved artifact. Try the exercises before opening the answer key.

| Question | Where to look | What to establish |
| --- | --- | --- |
| Did it run and how long did it take? | Prefect → Flow Runs → select the execution | State, start time, duration and task timeline. Queue delay differs from inference time. |
| What failed? | First red task → Logs | Read the first specific error. Record its case ID and expected versus observed value. Later exceptions may repeat it. |
| Which parameters did it use? | Prefect parameters, then MLflow parameters and tags | Match IDs, scenario, model hash, dataset hash and rules. Missing parameters can indicate an early exit. |
| How far did it get? | MLflow → Artifacts | Identify the last durable output. A missing metric is unavailable, never zero. |
| How well did it perform? | MLflow → Metrics and predictions.csv | Reconcile total errors and words. Find MY01 in the mock run and explain its own WER. |
| Which variant did better? | Select the two mock runs and compare | Check matching reference and normalisation versions. Compare WER, CER and MY01. |
| How can I recover? | Deployment → Run with parameters | Record the failed ID. Rerun with ready and the same package. Confirm a new ID, all cases and the final report. |

<details>
<summary>Answer key and recovery steps</summary>

- **Mock** — Baseline MY01 has one substitution in four words. Candidate MY01 is correct. Across six cases WER falls from 4/28 to 1/28. MY02 still differs.
- **Exercise A** — An in-memory transfer was truncated. Compare the file digest with the manifest for the case in the audio task error. In a real delivery, quarantine it and request a clean copy. Never replace the expected digest just to pass validation.
- **Exercise B** — One adapter response was dropped. Compare the IDs in dataset.json and predictions_raw.json. Retry the missing case in a production system or rerun the intact demo. Scoring only the remaining clips would hide the omission.
- **Missing** — The flow completed a valid intake decision. Read request.md and the decision tag. Scoring is pending.
- **Environment failure** — If raw processing reports a missing FFmpeg executable, check the background runner’s PATH as well as your terminal. The demo checks common Homebrew locations.

</details>

## 5. When your team sends a real model

The following is the operational handoff plan. The working demo implements a small subset. Keep project deliveries separate from the public fixtures. See the [solution design](docs/STT-Evaluation-Design.md).

### A. Receive and identify the model

1. Preserve the original delivery in restricted storage, record sender, revision, time and checksum, and compare with an independently supplied digest. On macOS use `shasum -a 256 model.zip` and `unzip -l model.zip` to inspect the delivery.
2. For a bare checkpoint request architecture, runtime and versions, loader, tokenizer, feature processor, decoding parameters, language, sample format and limits. For a ZIP inspect the inventory and paths before extraction. Review any required code and dependencies before execution. A file extension alone cannot identify how to run a model.
3. Ask for one non-test audio clip, expected transcript and the precise inference command. Reproduce that result through an adapter with the same settings. Confirm how errors and timeouts are reported. If training hosts the model, agree on a pinned endpoint revision instead.
4. Ask for TRAIN and VALIDATION inventories tied to the revision. Request IDs, source families, intervals and compatible transcript, speaker and audio hashes where permitted. Keep held-out answer keys with evaluation.

### B. If evaluation data exists

The evaluation lead owns acceptance and the frozen split. A data team, training team or evaluator may prepare it. Confirm who selected it, who saw labels, whether it influenced training or tuning, and whether the recordings represent intended users.

| Delivery | Next action |
| --- | --- |
| Prepared audio with references | Verify the manifest version, permissions, IDs, hashes, durations, actual sample format, transformations and transcript review evidence. Skip conversions already applied. |
| Raw audio with references | Preserve originals. Apply the agreed inference-time decoding, channel handling, segmentation and resampling exactly once. Check reference alignment after segmentation. Record tool versions and output hashes. |
| Audio without reliable labels | Run an inference smoke test. Arrange independent listening and correction before reporting verified accuracy. Keep automatic-caption agreement separate. |

Match the production input and feature-processing contract. If the serving endpoint already resamples or extracts features, send the format it expects. Keep random augmentation, speed perturbation and training-only masking out of the primary evaluation. Put deliberate noise tests in their own labelled slice. Apply the same scoring normalisation to both texts after inference.

Freeze a small EVAL_DEV set for integration and an independent TEST set for decisions. Reconcile every case and retain failures. Share the model revision, dataset version, preprocessing, rule versions, coverage, exceptions and example errors with the results.

### C. If evaluation data is missing

Run the missing scenario to generate a draft request locally. Agree who prepares the data before collecting it yourself. A short request for the training lead:

> Could you send the model version, loader or endpoint, exact inference settings and one working example? Who owns the held-out Malaysian English recordings and reviewed transcripts? If I’m preparing them, can you share the training and validation inventory plus the preprocessing contract so I can check independence?

When preparing it yourself, define the target users, recruit authorised speakers, label verbatim speech and record source families before generating variants. Keep the same recordings, excerpts, augmented copies and synthetic descendants in one split. Hold out speakers when claiming generalisation to new voices. Review repeated scripts and near-duplicates against training and validation. Common phrases can legitimately recur. Document any deliberately unseen-script test separately.

Training overfitting means model performance fails to generalise. Evaluation leakage occurs when test material has influenced model development. Repeated tuning against a visible test set can also bias its scores. Keep fresh held-out examples and log any unverifiable overlap. The teams need compatible handoff schemas and ID conventions. Each can maintain its own internal tables.

**Automation boundary.** The demo validates the pinned model and sample hashes, converts audio, scores, reconciles predictions and generates a missing-data request. Production work still includes a team-specific adapter, full manifest validation, validation of real cross-team inventories and production-scale overlap queries, reviewer approval, retry recovery and the DuckDB catalogue.

## 6. Check for overlap before inference

Open [Prefect deployments](http://127.0.0.1:4200/deployments) and choose **stt-overlap-demo**. This uses the handoff flow with a separate default inventory. Use **Run** with parameters, keep `scenario=ready` and `package=zip`, and change only `inventory`. The original handoff defaults to unknown. The six-case mock flow is independent.

| Inventory | Expected gate | What to look for |
| --- | --- | --- |
| `per_case` | PARTIAL | One case per outcome. Only PASS reaches Whisper. |
| `mixed` | BLOCK | Four findings affecting three distinct cases. No inference or WER. |
| `review` | REVIEW | One equal normalised transcript. Hold the batch for a reviewer. |
| `clean` | PASS | No matches with the fictional inventory. Continue to developmental scoring. |
| `unknown` | UNKNOWN | No training inventory. Exploratory scoring only. Match count is unavailable. |

**Try mixed first.** Open the task named **Check TRAIN and VALIDATION overlap** in the Prefect run. In its logs, find the rule, case ID and opposing split. Follow the MLflow link and match the `prefect_run_id` tag. Check `overlap_demo_decision` and open **Artifacts → overlap → summary.md**. A Completed workflow can have a BLOCK decision because the check succeeded. Review and block runs have no predictions or WER. The normalised transcript match alone never blocks this exercise.

| Evaluation clip suffix | Mock item | Evidence | Disposition |
| --- | --- | --- | --- |
| 0005 | TRAIN T01 | Identical audio hash despite different IDs | Block |
| 0006 | TRAIN T02 | Same normalised text hash, different audio hash | Review |
| 0007 | VALIDATION V01 | Synthetic child points to the evaluation audio and shares its family | Block, with a second family finding |
| 0009 | None | No match under enabled rules | Unflagged |

**Trace the evidence.** Download `training_manifest.parquet` and `evaluation_manifest.parquet` from the same run’s overlap folder. Filter the former by `split` for TRAIN or VALIDATION. Compare T01’s audio hash with 0005, then compare V01’s parent hash with 0007. The report JSON contains snapshot digests, skipped checks and all matched pairs. For unknown, only the evaluation snapshot exists. Keep downloaded files outside Git.

**Compare the branches.** Repeat with review, then clean. In MLflow compare `affected_cases` with `overlap_findings` and check which runs have a scorecard. Changing the mock inventory demonstrates branch behaviour. In a real investigation preserve the initial snapshot, resolve evidence with the owner, quarantine confirmed reuse, freeze a revised set and rerun. Never discard evidence to obtain a pass.

**Scope.** Only the four public evaluation clips are real. TRAIN and VALIDATION are mock metadata, including a simulated parent relationship. The raw scenario uses original FLAC digests and ready uses WAV digests. Both use the existing demo text normaliser. The actual Whisper inventory is unavailable, so the separate `overlap` tag stays unknown. The demo checks exact audio, direct parent links in either direction, shared source intervals, family IDs and exact normalised text. It has no speaker keys, near-text search or acoustic fingerprint comparison. It does not ingest arbitrary external inventories or implement reviewer sign-off. Agree on a shared manifest contract before importing real deliveries.

### Route individual clips and resolve findings

Set `inventory=per_case`, `scenario=ready`, `package=zip`. The exercise masks one source family only in the demo manifest. It keeps the original files intact. Compare **overlap/summary.md** and **overlap/report.json** with **predictions.csv**. The first two account for all four clips. Only 0009 should appear in predictions. `affected_cases` counts matched records, while the four `cases_*` metrics count final decisions including missing evidence. The PARTIAL score covers one of four clips and cannot represent the full set.

| Clip | Decision | Action before the next run |
| --- | --- | --- |
| 0005 | BLOCK | Preserve the match to T01. Quarantine the clip and trace the source family. Replace it with independent material of comparable difficulty. |
| 0006 | REVIEW | The normalised text matches T02 exactly. Verify recording independence and whether the test requires unseen scripts. Record reviewer, reasoning and decision. |
| 0007 | UNKNOWN | Request the missing source family identifier. Repeat the check before admitting this clip. |
| 0009 | PASS | Score for development and preserve the case ID. |

The original `mixed` fixture blocks the whole batch. The original `unknown` scenario lacks the entire training inventory and permits exploratory inference. The new exercise holds individual unknown cases. These are explicit development policies. Actual Whisper training coverage remains unknown in all modes.

**Recovery.** Keep the original manifest, findings and report. Send the training owner the model revision, match IDs, source evidence and split. Confirm whether a protected test case entered training, validation or model selection. If the evaluation sample can be replaced, select independent replacements before looking at their scores. Freeze a new dataset version, check coverage and overlap again, then compare all candidates on that same version. Flag earlier scores that depended on compromised cases. Avoid silently dropping hard examples.

**Retraining decision.** A new independent test set can usually evaluate the current model. Escalate when training used prohibited material, a fixed benchmark must stay independent, or the team needs an uncontaminated training or selection process. The training lead may need to repeat model selection or retrain from a clean checkpoint after correcting the source split. Replacing test clips cannot undo what a model has already learned.

**Reading the earlier runs.** The mixed run executes four tasks and saves six MLflow files. Clean executes nine and saves nine. The additional steps are transcription, reconciliation, normalisation, scoring and publication. Additional files are predictions_raw.json, predictions.csv and scorecard.md. MLflow starts before the model delivery check so it can preserve the evidence even for withheld runs. A skipped check reports missing coverage. Look at the findings array for the rule that actually matched.

### Interpreting an overlap finding

- **Overlap** describes what is shared. Two speakers saying “Good morning” can be legitimate. Reusing the same clip undermines an independent test.
- **Leakage** means information meant to be held out influenced development or scoring. Direct reuse and repeatedly tuning on a final test are two routes. Tuning on a designated development set is expected.
- **Overfitting** means the model learned training-specific patterns that generalise poorly. A large train-to-test gap warrants investigation. Different microphones, accents or reference quality can also create a gap. Overlap can hide poor generalisation, and a clean inventory cannot prove the model generalises.

Run the small regression suite from the repo root with `.venv/bin/python -m unittest discover -s tests`.
