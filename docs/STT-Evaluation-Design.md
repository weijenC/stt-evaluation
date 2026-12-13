# Speech-to-Text Model Evaluation Framework

**Solution design draft v0.3** — 13 December 2026  
**Status** — For business and engineering review

## 1. Purpose and business decision

The first model will be trained mainly on synthetic speech. The business owner needs to know how accurately it transcribes real people, which mistakes matter to users and where the team should invest the next round of development effort.

The proof of concept (POC) has two milestones.

1. **Before the model exists**, demonstrate that the evaluation pipeline detects known errors, accounts for every test case and produces a repeatable report.
2. **When the first model arrives**, measure performance on held-out human recordings and identify the most important failures. Use the evidence to decide whether to expand the trial, improve the model or collect better test data.

### Three questions for the business owner

- Who will use the transcript, and what will they do with it?
- Which mistakes would cause the most trouble? One real example would help.
- Which Malaysian English speaking situations and recording conditions should the trial prioritise?

The answers determine the test population, the information that needs special scoring and the conditions for moving to a larger trial.

## 2. Confirmed scope and working assumptions

**Confirmed.** The model transcribes English speech from Malaysian speakers. The POC covers English only. The team plans to use recorded human speech and a majority of synthetic speech for training. Training, evaluation and benchmarking are proceeding in parallel. The team has no model prototype yet. The current deliverable is the evaluation design.

**Agreed POC direction.** Use general Malaysian English while the first business application remains undecided.

**Assumed for this draft.** The following choices allow design work to proceed. The team can revise them before collecting the final test set.

| Working assumption | Design implication | Who should confirm |
| --- | --- | --- |
| A user submits an audio file and receives a transcript for review. | Evaluate complete files in batches. If users need live captions, add time to first text and finalisation delay. | Business owner |
| Each clip contains one speaker. | Tag accents and include local vocabulary. Flag overlapping speech for a separate trial. | Business owner |
| Amounts, dates and names are examples of important information. | Label these fields separately until the owner identifies the actual business priorities. | Business owner |
| The initial input is mono, 16 kHz, 16-bit PCM WAV. The output is a plain-text transcript. | Standardise the POC files and wrap each model behind the same interface. Preserve original recordings. | Training lead |
| The team can obtain independent human recordings and checked transcripts. | Reserve test data before training. Record any missing coverage in the report. | Data and training leads |
| A local run of [Whisper base.en](https://huggingface.co/openai/whisper-base.en) can provide the first English baseline. | Use prepared predictions to validate scoring if a baseline is unavailable. | Benchmarking lead |

**Open decision.** No quality or speed thresholds have been approved. The first report will show measurements and examples. The business owner and evaluation lead should agree on acceptable error levels and any critical failures that block a wider trial before reviewing the candidate’s scores.

## 3. Evaluation strategy

Use **human-verified Malaysian English recordings** as the primary evidence of usability. Report synthetic speech separately to investigate how training transfers to real recordings. Keep silence and invalid files in their own reliability checks.

| Business question | Primary evidence | How to interpret it |
| --- | --- | --- |
| Can people rely on the transcript? | Word error rate on human speech, with counts of failed requests | Inspect common substitutions, missing speech and added words. |
| Does it preserve important details? | Correct critical fields out of all expected fields | Review each changed amount, name or date and record the consequence. |
| Who or what does it struggle with? | Error rates by accent, noise, speaking speed and speaker | Show sample and speaker counts alongside each result. |
| Does synthetic performance carry over? | Difference in word error rate on paired human and synthetic clips | Check whether the same phrases fail in both versions. |
| Does it invent speech or fail silently? | Text on non-speech clips, empty transcripts on speech and request failures | Inspect the audio, raw response and error status. |
| Is batch processing practical? | Processing time relative to audio duration | Record hardware, model settings and batch size so comparisons are meaningful. |

### Worked example

A speaker says “Please transfer fifty ringgit.” The model returns “Please transfer fifteen ringgit.”

One of four words changed, giving a word error rate of 25%. The amount also changed from RM50 to RM15, so the amount check fails. A transcript ending in “ringgits” instead would also have one word error, but the amount would still be correct. The report should distinguish the two outcomes. This example illustrates a scoring rule. The intended business application is still open.

## 4. Proposed test dataset

### Pilot and expanded sample

Start with **six short human clips, six matched synthetic clips and one case each for silence and corrupt input**. Use a few approved speakers, include local names and amounts, and manually check at least two pairs end to end. This 14-case dry run tests ingestion, pairing, scoring and recovery. If only synthetic audio is available, exercise that branch and mark human coverage pending.

For the expanded POC, propose **106 cases**. The 48 human clips allow a balanced speaker plan. Add one synthetic counterpart per clip, five non-speech clips and five invalid files. The counts below are recruitment targets, subject to available permissions and metadata.

| Age band | Men or boys | Women or girls | Total speakers |
| --- | ---: | ---: | ---: |
| Adults aged 18–59 | 18 | 18 | 36 |
| Older adults aged 60+ | 3 | 3 | 6 |
| Children under 18 | 3 | 3 | 6 |
| **Total** | **24** | **24** | **48** |

Aim for one clip per distinct speaker. Within each of the three requested self-identified groups (Malay, Chinese and Indian), target 12 adults, two older adults and two children, with an even gender split where feasible. These overlapping quotas describe the same 48 people. They explore coverage and do not estimate Malaysian population shares. Retain other and unknown responses and report gaps. Use voluntary metadata only. Never assign ethnicity from a name, face, accent or voice. Capture accent separately. For children, use appropriately authorised recordings with guardian permission or leave those slots pending.

| Dimension across the same 48 human clips | Proposed coverage | Control |
| --- | --- | --- |
| Setting | 24 indoor and 24 outdoor | Tag actual noise separately. Include quiet outdoor and noisy indoor clips. |
| Pace | 12 slow, 24 typical, 12 fast | Store words per minute from checked text and speech duration. Use the bottom quarter, middle half and top quarter for this pilot. Freeze the cutoffs with the dataset. |
| Critical content | At least 10 clips with labelled fields | Include local places, dates and easily confused amounts. Distribute them across groups. |

Spread conditions across groups so that, for example, one group does not supply all noisy clips. Report distinct speakers, channels and words per slice. For a controlled noise test, add noise to a copy of the same clean clip and compare the pair separately. Keep these variants outside the 106-case count.

### Source and reference policy

Use YouTube to find creators and relevant speech. Obtain authorised originals and captions directly from creators or through an allowed export. Record permitted purposes separately for evaluation, training and synthetic generation. Public playback alone does not establish reuse rights. YouTube restricts automated access and downloads, and the official captions download endpoint requires caption editing permission. See [YouTube terms](https://www.youtube.com/static?template=terms) and [caption API](https://developers.google.com/youtube/v3/docs/captions/download).

| Reference status | Meaning | Report |
| --- | --- | --- |
| `auto_caption` | Unreviewed caption aligned to a human clip | Pipeline dry run and agreement with captions |
| `tts_script` | Exact text supplied to the speech generator | Agreement with the intended script |
| `verified` | Reviewer listened to this audio and confirmed or corrected the spoken words | Eligible for accuracy reporting, split by audio source |
| `disputed` | Unclear audio, misalignment or unresolved disagreement | Quarantine with reason and count |

If a speaker says “fifty” and the caption says “fifteen”, a correct recogniser receives an error against the caption. A synthetic voice reading “fifteen” creates a different utterance. Review the human clip first when possible, then generate audio from the corrected text. A script can also differ from the synthesiser’s pronunciation. Check both recordings before including a pair in the verified gap. [YouTube’s caption guidance](https://support.google.com/youtube/answer/6373554?hl=en) identifies accent and noise as sources of error.

### Preparation and independence

1. Preserve the source ID, track language, timestamps, caption origin and checksum. Split at utterance boundaries and align captions to the actual clip. Flag mixed-language speech, music, overlap and clipped words for review.
2. Assign each source family to development, training or held-out evaluation before generating variants. Group by speaker, recording and shared script to prevent leakage. Check file hashes, parent IDs and normalised text against the training manifest. Record unknown overlap with public pretrained models.
3. Generate one clip per eligible script using a licensed stock TTS voice. Record voice, model revision, settings, seed when available and parent reference version. Verify the output is playable and non-empty. Keep generator metadata separate from human demographics. A synthetic copy adds no independent human speaker.
4. Freeze the manifest, audio hashes, reference versions and rules. A corrected script creates a new version. Regenerate affected synthetic clips or exclude mismatched pairs. Use fresh held-out cases after tuning on disclosed failures.

### Test manifest

Export one record per case from the database into a frozen JSON Lines manifest.

| Field group | Fields | Rule |
| --- | --- | --- |
| Identity | `case_id`, `dataset_version`, `audio_path`, `audio_hash` | Each case ID is unique within a version. |
| Provenance | `source_type`, `speaker_id`, `generator_id`, `pair_id` | Identify the source and link matched scripts. Use null for inapplicable fields. |
| Lineage | `source_id`, `start_ms`, `end_ms`, `parent_case_id`, `reference_version_id`, `reference_status`, `usage_scope` | Pin the exact input and label used. |
| Speaker and setting | `speaker_version_id`, `age_band`, `gender`, `self_reported_group`, `setting`, `words_per_minute` | Export only approved attributes. Leave unavailable values null. |
| Conditions | `category`, `language`, `accent`, `noise`, `speed`, `duration_sec`, `sample_rate_hz` | Record unknown values explicitly. |
| Expected result | `expected_behavior`, `reference_text`, `critical_entities` | Expect a transcript, an empty response or a controlled error. Store each critical field’s type and accepted value. |

## 5. Scoring specification

### Normalisation implementation

Use a small version-controlled Python module around [JiWER](https://github.com/jitsi/jiwer). Use its transforms for lowercasing and whitespace cleanup, then its word and character alignment functions for scoring. Maintain a short Malaysian English rule file for currency, abbreviations and agreed spelling variants. Parse currency and decimals before removing punctuation. Avoid ambiguous conversions such as expanding every occurrence of “Dr” without context.

Preserve the original text. Apply the same versioned normalisation rules to references and predictions. For English, standardise case, whitespace and punctuation. Expand approved number and currency formats consistently. Treat “RM50” and “fifty ringgit” as equivalent while preserving the distinction between fifteen and fifty. Retain spoken fillers for the initial verbatim trial.

Save both minimally cleaned and fully normalised scores with the rule version. Test that “RM50” matches “fifty ringgit”, “RM15” differs from “RM50”, and a second normalisation pass leaves text unchanged. Review cases where a rule changes the critical field outcome.

### Metrics by reference status and audio source

| Metric | Calculation and scope |
| --- | --- |
| Word error rate (WER) | Sum word substitutions, deletions and insertions across scored clips, then divide by total reference words. Report as a percentage. Lower is better. |
| Character error rate (CER) | Repeat the calculation on characters, excluding spaces under the proposed English rules. Use this as a secondary diagnostic. |
| Critical field accuracy | Correct expected fields divided by all labelled fields. Compare canonical values by field type and occurrence. Missing or incorrect values fail. Flag invented fields separately. |
| Real–synthetic gap | Human WER minus synthetic WER in percentage points, using only complete matched pairs. Report the number of pairs and exclusions. |
| False speech rate | Non-speech clips returning words divided by successfully processed non-speech clips. Inspect raw output before stripping punctuation. |
| Request failure rate | Errors and timeouts on valid files divided by all valid files submitted. Track unexpected empty transcripts on speech separately. |
| Invalid input handling | Invalid files returning the expected controlled error divided by all invalid cases. A timeout or crash fails the check. |
| Real-time factor (RTF) | Total inference time divided by total audio duration for successfully processed speech. An RTF of 0.2 means two seconds of processing for ten seconds of audio. |

**Accounting rules.** An empty successful response to speech counts as deletion of every reference word. A technical failure has no transcript to score. Exclude it from WER, report the scored count against the planned count and count any expected critical fields as missed. Exclude non-speech and invalid inputs from WER. Report an unavailable metric as N/A when its denominator is zero.

**Comparison rules.** Use the same cases for each model comparison. Show paired results on common successful cases alongside each model’s full failure counts. A lower WER with more failed requests warrants investigation. The overall human WER describes the proposed test mix, which may differ from actual traffic.

Method reference — [Hugging Face Audio Course, evaluation metrics for speech recognition](https://huggingface.co/learn/audio-course/en/chapter5/evaluation).

## 6. Evaluation architecture, process flow and model interface

### Data preparation flow

```mermaid
flowchart TD
    Input[Authorised recordings and captions] --> Raw[(Original files and source metadata)]
    Raw --> Clip[Segment audio and align captions]
    Clip --> Split[Assign source families to dataset splits]
    Split --> Check{Reference reviewed?}
    Check -->|Yes| Gold[Verified human transcript]
    Check -->|No| Silver[Provisional caption]
    Gold --> Pair[Link human clip and script version]
    Silver --> Pair
    Pair --> TTS[Generate stock voice if authorised]
    TTS --> QA[Check audio and assign reference status]
    QA --> Freeze[Freeze evaluation manifest]
    Pair --> Freeze
    Freeze --> DB[(DuckDB catalogue and file paths)]
```

### Framework architecture

The evaluation runner reads the test manifest and calls a model adapter, a small component that translates the common evaluation request into the format each model accepts. The scoring code can then process prepared outputs, an existing system or the team’s future model in the same way.

```mermaid
flowchart TD
    Data[(Versioned manifest and audio)] --> Loader[Dataset loader and validator]
    Loader -->|Test cases| Runner[Evaluation runner]
    Loader -->|References and expected behaviour| Score
    Runner -->|Case ID, audio and settings| Adapter[Model adapter]
    subgraph Sources[Select one source per run]
        Mock[Prepared predictions]
        Base[Existing STT system]
        Team[Team STT model]
    end
    Adapter <-->|Case ID and response| Mock
    Adapter <-->|Audio and response| Base
    Adapter <-->|Audio and response| Team
    Adapter -->|Transcript or error| Runner
    Runner -->|Raw responses and timing| Log[(Run records)]
    Log --> Score[Text normalisation and case scoring]
    Score --> Results[(Case results)]
    Results --> Aggregate[Metric aggregation and coverage checks]
    Aggregate --> Report[Business scorecard and error review]
    Results --> Benchmark[Benchmarking team]
```

The scorer receives the versioned references and their review status directly from the loader. This keeps the answers hidden from the STT model and lets the team repeat scoring from saved responses without running the model again.

### Process flow for one evaluation run

The runner validates the full dataset before processing individual cases. A deliberately corrupt file is a valid test fixture when its expected outcome is a controlled error.

```mermaid
flowchart TD
    Start[Select model, dataset and scoring rules] --> Check{Manifest and fixtures valid?}
    Check -->|No| Fix[Report issues and correct the dataset]
    Fix --> Check
    Check -->|Yes| Run[Submit next case and record response time]
    Run --> Save[Save raw response or error]
    Save --> Type{Expected behaviour?}
    Type -->|Transcribe speech| OK{Request succeeded?}
    OK -->|Yes| Words[Normalise and score words and critical fields]
    OK -->|No| Fail[Record failure and missed fields]
    Type -->|Return no text| Silence[Check for invented words or request failure]
    Type -->|Reject invalid audio| Invalid[Verify controlled error]
    Words --> Result[Save one final result per case]
    Fail --> Result
    Silence --> Result
    Invalid --> Result
    Result --> More{More cases?}
    More -->|Yes| Run
    More -->|No| Totals[Reconcile counts and aggregate by test group]
    Totals --> Review[Review errors and publish the scorecard]
```

### Workflow responsibilities

| Step | Responsibility | Output |
| --- | --- | --- |
| 1. Validate | Check IDs, files, reference labels and paired scripts. Allow deliberately invalid audio through to the error test. | Input validation report |
| 2. Transcribe | Pass audio and supported settings to the adapter. Keep reference text and expected fields hidden from the model. Record timing and errors. | Raw response for every case |
| 3. Score | Normalise text, align words and characters, compare critical fields and check expected behaviour. | Case-level results |
| 4. Aggregate | Reconcile planned and completed cases. Group by source, conditions and error type. | Scorecard and coverage counts |
| 5. Review | Listen to important failures, verify labels and record likely causes or unresolved questions. | Error examples and recommended next actions |

### Proposed adapter contract

The runner submits a case ID, audio location and optional language hint. A local function or service can implement the contract. The runner measures elapsed time from submission to response. The example below is illustrative.

```json
{
  "case_id": "TC-086",
  "audio_path": "audio/TC-086.wav",
  "language": "en"
}
```

```json
{
  "case_id": "TC-086",
  "status": "ok",
  "transcript": "Please transfer fifteen ringgit",
  "error_code": null
}
```

An empty string is a valid response for silence. On error or timeout, use a null transcript and a specific error code. Save every attempt and select one final result per run and case so a retry cannot inflate the sample count.

### Run outputs

- **Run metadata in JSON** includes run ID, model identifier and version, dataset version, scoring rules, decoding settings, hardware, batch size and timestamp.
- **Case results in CSV or JSON Lines** include case ID, status, raw and normalised texts, reference word count, error counts, critical field results, duration and latency.
- **Summary in Markdown** includes the business assessment, coverage, scorecard, examples and proposed actions. The benchmarking owner receives the same underlying results.

### Database and operational design

**POC default** — Run Python with one local [DuckDB writer process](https://www.duckdb.org/docs/current/connect/concurrency). Store audio and source files in protected folders by content hash. Keep file paths, checksums, versions, run state and results in DuckDB. Export Parquet snapshots for analysis and JSON Lines for the runner. If independent services or reviewers need simultaneous writes, move operational tables to PostgreSQL and retain the same file layout.

| Table | Grain and key | History policy |
| --- | --- | --- |
| `source_asset` | One source revision per source ID and checksum | Append revisions. Track source URL, usage scope, publisher and original timestamps. |
| `speaker_version` | One effective version per pseudonymous speaker ID | SCD2 for approved attributes used in historical reporting. |
| `audio_clip` | One immutable audio asset per clip ID | Link source, offsets, checksum, parent and generator configuration. |
| `reference_version` | One text or review revision per clip and version | Append corrections with reviewer ID, reason and predecessor. |
| `dataset_case` | One row per dataset version and case ID | Freeze clip, reference and speaker version keys, split, pair and labels. |
| `evaluation_run` | One execution per run ID | Pin model revision, code commit, environment, rules and dataset. Track start, completion and status. |
| `inference_attempt` | One row per run, case and attempt number | Append response, latency, error code and retry reason. |
| `case_result` | One final row per run and case | Link selected attempt and metric counts. Rescoring creates a new run linked to saved predictions. |
| `load_batch` | One ingestion attempt per batch ID | Store counts, watermark, job version, timestamps and reconciliation status. |

**Audit fields.** Use UTC timestamps. Keep `source_created_at` for original publication when known, `created_at` for first creation of the internal record, `loaded_at` for warehouse ingestion and `updated_at` for the last mutable change. Carry `batch_id`, `source_system`, `record_hash` and `created_by` through staging. Retain `run_id` and `case_id` on operational logs. Derive load lag from source and load time only when the source time is known.

**Slowly changing dimensions.** Use SCD1 (overwrite) for current operational pointers such as the active file location. Use SCD2 (retain history) when a speaker classification changes. Close the old row and insert its successor in one transaction, with `valid_from`, exclusive `valid_to` and `is_current`. Enforce one active version and no overlapping intervals per speaker. Frozen manifests join by version key. Immutable audio, labels and run facts retain their own IDs.

**Recovery.** Stage each batch and validate keys, hashes, durations and permitted use. Quarantine rejected rows with a reason. Replaying the same source revision and offsets should reuse the clip. Include script version, voice and synthesis settings in the generation key. Commit accepted rows and the watermark together. Reconcile input counts against accepted, duplicate and quarantined records. Resume a failed run from unfinished cases and publish only after every planned case has a final status.

**Trace example.** For a disputed amount, follow run and case IDs to the chosen attempt, raw prediction, rule version and pinned transcript. Follow the clip ID to the original source, time range and ingestion batch. Correct the reference in a new version and rescore the saved prediction so the effect of that correction is visible.

## 7. Example business report

**Fictional results for the expanded trial.** Assume 48 verified pairs, five non-speech clips and five invalid files. Pilot reports show provisional caption and script agreement separately. If no verified recordings are available, report verified WER as pending.

| Measure | Illustrative result | Interpretation |
| --- | ---: | --- |
| Malaysian human speech WER | 60 errors / 500 words = 12% | Review the most consequential mistakes across 48 speakers. |
| Matched synthetic WER | 20 / 500 = 4% | Human WER is 8 percentage points higher on the same scripts. |
| Noisy human subset WER | 24 / 100 = 24% | Check actual noise and microphone quality. |
| Critical fields correct | 9 / 10 | One amount changed from RM50 to RM15. |
| False speech on non-speech | 1 / 5 | Replay the affected clip and expand this small group. |
| Valid request failures | 0 / 101 | All valid files returned a response. |
| Controlled invalid-file errors | 5 / 5 | All invalid cases produced the expected error. |
| RTF | 0.23 | 23 seconds of processing per 100 seconds of speech. |

**Example recommendation.** Investigate the amount substitution first if users act on transcribed amounts. Compare the same recordings with and without added noise. The human–synthetic gap warrants investigation. These results alone cannot establish whether the training mix caused it.

## 8. Ownership and delivery plan

| Owner | Proposed responsibility |
| --- | --- |
| Business owner | Confirm the first use case, priority errors, target users and acceptance criteria. Decide whether to expand the trial. |
| Training lead | Provide model access, supported audio formats, version details and training-data overlap checks. Investigate confirmed model errors. |
| Evaluation lead | Maintain test cases, references, scoring rules, runner and reports. Review errors and explain limitations. |
| Benchmarking lead | Select comparable systems, agree on test conditions and compare quality, infrastructure performance and cost. |

### Milestones and completion criteria

1. **Design review.** Confirm the business assumptions in section 2, agree on the adapter contract and assign owners for recordings and reference review.
2. **Scoring dry run.** Use prepared outputs for a perfect transcript, a changed amount, an equivalent currency format, empty speech output, invented words on silence, a timeout and a corrupt file. Verify expected scores and reconcile every case.
3. **Baseline trial.** Run an existing STT system on the frozen set when available. Review failure examples and agree on targets before opening candidate results. Record any unavailable baseline or missing test group.
4. **First candidate review.** Swap in the team’s model, repeat the run and deliver the scorecard, case results and prioritised failures. Identify which changes deserve a larger follow-up test.

The evaluation POC is complete when a teammate can reproduce the scores from saved predictions, trace each reported error to a test case and account for every input. Model acceptance is a separate business decision based on agreed targets and sufficient real-world coverage.

### Deferred scope

Streaming latency, speaker identification, overlapping conversations, multilingual expansion, load testing, dashboards and automated release checks can follow once the intended workflow and first trial results justify them.
