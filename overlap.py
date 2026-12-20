"""Development-only comparison of two small, versioned inventory snapshots."""
import hashlib
from pathlib import Path

import mlflow
import pyarrow as pa
import pyarrow.parquet as pq
from prefect import task
from prefect.artifacts import create_markdown_artifact

from mock_evaluation import normalize

SCHEMA = pa.schema([
    (name, pa.int64() if name in {"start_ms", "end_ms"} else pa.string())
    for name in """item_id split source_system source_id start_ms end_ms source_family_id
    source_type audio_sha256 parent_audio_sha256 transcript_sha256 speaker_key audio_fingerprint""".split()
])


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def demo_rows(cases, mode, audio_format):
    evaluation = []
    for case in cases:
        key = case["case_id"]
        evaluation.append(dict(
            item_id=key, split="EVAL_DEV", source_system="librispeech", source_id=key,
            source_family_id=f"librispeech/{key}", source_type="human",
            audio_sha256=case[audio_format], transcript_sha256=sha(normalize(case["reference_text"])),
        ))
    inventory = []
    for key, split in [("T01", "TRAIN"), ("T02", "TRAIN"), ("V01", "VALIDATION"), ("V02", "VALIDATION")]:
        inventory.append(dict(
            item_id=key, split=split, source_system="fictional", source_id=key,
            source_family_id=f"fictional/{key}", source_type="human",
            audio_sha256=sha("mock-audio-" + key), transcript_sha256=sha("mock phrase " + key.lower()),
        ))
    if mode in {"review", "mixed", "per_case"}:
        inventory[1]["transcript_sha256"] = evaluation[1]["transcript_sha256"]
    if mode == "per_case":
        inventory[0]["audio_sha256"] = evaluation[0]["audio_sha256"]
        # Simulate a missing lineage field only in this demo snapshot.
        evaluation[2]["source_family_id"] = None
    if mode == "mixed":
        inventory[0]["audio_sha256"] = evaluation[0]["audio_sha256"]
        inventory[2].update(source_type="synthetic", parent_audio_sha256=evaluation[2]["audio_sha256"],
                            source_family_id=evaluation[2]["source_family_id"])
    return evaluation, inventory


def match_rules(left, right):
    audio = left["audio_sha256"]
    other = right["audio_sha256"]
    if audio == other:
        yield "BLOCK", "EXACT_AUDIO"
    if audio == right.get("parent_audio_sha256") or other == left.get("parent_audio_sha256"):
        yield "BLOCK", "PARENT_AUDIO"
    same_source = (left["source_system"], left["source_id"]) == (right["source_system"], right["source_id"])
    if same_source:
        bounds = [row.get(k) for row in (left, right) for k in ("start_ms", "end_ms")]
        if None not in bounds and max(bounds[0], bounds[2]) < min(bounds[1], bounds[3]):
            yield "BLOCK", "SHARED_INTERVAL"
        else:
            yield "REVIEW", "SAME_SOURCE"
    if left.get("source_family_id") and left["source_family_id"] == right["source_family_id"]:
        yield "REVIEW", "SAME_FAMILY"
    for field, rule in [("transcript_sha256", "SAME_TEXT"), ("speaker_key", "SAME_SPEAKER")]:
        if left.get(field) and left[field] == right.get(field):
            yield "REVIEW", rule


def compare(evaluation, training):
    findings = [
        dict(case_id=case["item_id"], split=item["split"], item_id=item["item_id"],
             severity=level, rule=rule)
        for case in evaluation for item in training
        for level, rule in match_rules(case, item)
    ]
    affected = {f["case_id"] for f in findings}
    decision = "PASS"
    if findings:
        decision = "BLOCK" if any(f["severity"] == "BLOCK" for f in findings) else "REVIEW"
    return dict(decision=decision, findings=findings, affected_cases=len(affected),
                unaffected_cases=len(evaluation) - len(affected))


def route_cases(evaluation, findings):
    decisions = {}
    for case in evaluation:
        key = case["item_id"]
        matches = [row for row in findings if row["case_id"] == key]
        if any(row["severity"] == "BLOCK" for row in matches):
            status = "BLOCK"
        elif matches:
            status = "REVIEW"
        elif not case.get("source_family_id"):
            status = "UNKNOWN"
        else:
            status = "PASS"
        decisions[key] = status
    return decisions


def snapshot(folder, name, rows):
    path = Path(folder) / f"{name}_manifest.parquet"
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), path)
    mlflow.log_artifact(str(path), artifact_path="overlap")
    return pq.read_table(path).to_pylist(), hashlib.sha256(path.read_bytes()).hexdigest()


@task(name="Check TRAIN and VALIDATION overlap")
def check_overlap(cases, mode, folder, url, audio_format):
    evaluation, inventory = demo_rows(cases, mode, audio_format)
    evaluation, eval_hash = snapshot(folder, "evaluation", evaluation)
    report = dict(mode=mode, audio_format=audio_format, evaluation_sha256=eval_hash, evaluation_rows=len(evaluation),
                  actual_training_coverage="unknown", normalization_version="demo-v1",
                  skipped=["acoustic fingerprint", "near-duplicate text", "speaker keys unavailable"])
    if mode == "unknown":
        report.update(decision="UNKNOWN", findings=None)
        message = "No training inventory. Only exploratory inference is permitted."
    else:
        inventory, train_hash = snapshot(folder, "training", inventory)
        report.update(training_sha256=train_hash, training_rows=len(inventory),
                      **compare(evaluation, inventory))
        mlflow.log_metrics({"overlap_findings": len(report["findings"]),
                            "affected_cases": report["affected_cases"]})
        message = (f"Fictional TRAIN and VALIDATION inventory. {report['affected_cases']} of "
                   f"{len(evaluation)} cases flagged. Actual Whisper training coverage is unknown.")
    eligible = None
    if mode == "per_case":
        decisions = route_cases(evaluation, report["findings"])
        eligible = [key for key, status in decisions.items() if status == "PASS"]
        report["worst_finding"] = report["decision"]
        report["decision"] = "PARTIAL" if eligible else "HOLD"
        report["case_decisions"] = decisions
        report["missing_lineage"] = [r["item_id"] for r in evaluation if not r["source_family_id"]]
        report["eligible_ids"] = eligible
        report.pop("unaffected_cases")
        counts = {f"cases_{status.lower()}": list(decisions.values()).count(status)
                  for status in ("BLOCK", "REVIEW", "UNKNOWN", "PASS")}
        mlflow.log_metrics(counts)
        message = (f"Fictional inventory. {len(eligible)}/{len(cases)} eligible for development scoring. "
                   "UNKNOWN means missing source family. Actual training coverage remains unknown.")
    decision = report["decision"]
    lines = [f"# Overlap check — {decision}", message, f"[MLflow evidence]({url})"]
    if mode == "per_case":
        table = ["| Case | Decision | Next step |", "|---|---|---|"]
        actions = {"BLOCK": "Quarantine", "REVIEW": "Check evidence",
                   "UNKNOWN": "Request source family", "PASS": "Transcribe"}
        for key, status in decisions.items():
            table.append(f"| {key} | {status} | {actions[status]} |")
        lines.append("\n".join(table))
    if report["findings"]:
        table = ["| Evaluation case | Split | Item | Rule | Action |", "|---|---|---|---|---|"]
        for row in report["findings"]:
            table.append("| {case_id} | {split} | {item_id} | {rule} | {severity} |".format(**row))
        lines.append("\n".join(table))
    summary = "\n\n".join(lines)
    mlflow.log_dict(report, "overlap/report.json")
    mlflow.log_text(summary, "overlap/summary.md")
    mlflow.set_tag("overlap_demo_decision", decision)
    create_markdown_artifact(key="stt-overlap-check", markdown=summary)
    print(summary)
    return decision, eligible
