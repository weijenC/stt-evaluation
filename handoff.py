"""Single-model development rehearsal. No arbitrary uploads or model code."""
import io
import json
import os
import re
import tempfile
import wave
import zipfile
from pathlib import Path
from typing import Literal

import mlflow
import numpy as np
from prefect import flow, task
from prefect.artifacts import create_markdown_artifact
from prefect.runtime import flow_run
from pywhispercpp.model import Model

from mock_evaluation import prepare, publish, score
from overlap import check_overlap
from prepare_handoff import CORPUS, ROOT, SHA, WEIGHTS, digest, wav_bytes

Scenario = Literal["ready", "raw", "missing", "exercise-a", "exercise-b"]
REQUEST = """## Waiting for evaluation data

Please name the owner of the independent Malaysian English EVAL_DEV set.
Send approved recordings, timed references, review status, source families,
speaker keys where allowed, file hashes and the preprocessing history.
Please include the inference contract, a smoke-test example and the matching
TRAIN/VALIDATION inventory with coverage and known gaps. Exclude held-out
families from training. Keep reference text within the evaluation team.
"""


@task(name="Check model delivery")
def check_model(package, destination):
    if package == "zip":
        with zipfile.ZipFile(ROOT / "model.zip") as archive:
            if sorted(archive.namelist()) != sorted(["model.json", WEIGHTS]):
                raise ValueError("Unexpected archive contents")
            if archive.getinfo("model.json").file_size > 16384 or archive.getinfo(WEIGHTS).file_size > 80000000:
                raise ValueError("Package exceeds demo limits")
            metadata = json.loads(archive.read("model.json"))
            weights = archive.read(WEIGHTS)
    else:
        metadata = json.loads((ROOT / "model.json").read_text())
        weights = (ROOT / WEIGHTS).read_bytes()
    expected = dict(artifact_sha256=SHA, model_revision=SHA, location=WEIGHTS,
                    model_id="whisper-tiny.en", language="en", interface_version="whisper.cpp-ggml",
                    audio_format="PCM16 mono 16000 Hz", max_duration_sec=30, access_mode="local",
                    decoding_settings={"language": "en", "no_context": True})
    if metadata != expected or digest(weights) != SHA:
        raise ValueError("Model identity or input contract differs from the pinned demo")
    Path(destination).write_bytes(weights)
    return metadata


@task(name="Validate development package")
def intake(scenario):
    if scenario == "missing":
        return None
    manifest = json.loads((ROOT / "dataset.json").read_bytes())
    if manifest["source"] != CORPUS or manifest["split"] != "EVAL_DEV" or manifest["verification_status"] != "unverified":
        raise ValueError("Expected a provisional LibriSpeech development package")
    cases = manifest["cases"]
    ids = [row["case_id"] for row in cases]
    if len(set(ids)) != 4 or len(ids) != 4:
        raise ValueError("Expected four distinct development clips")
    for row in cases:
        if not re.fullmatch(r"[0-9]+-[0-9]+-[0-9]+", row["case_id"]) or not row["reference_text"].strip():
            raise ValueError("Missing transcript or invalid source ID")
    return manifest


@task(name="Verify audio and prepare PCM")
def prepare_audio(cases, scenario, folder):
    paths = {}
    extension = "flac" if scenario == "raw" else "wav"
    for row in cases:
        key = row["case_id"]
        data = (ROOT / f"{key}.{extension}").read_bytes()
        if scenario == "exercise-a" and not paths:
            data = data[:-64]
        if digest(data) != row[extension]:
            raise ValueError(f"{key}: received audio SHA-256 differs from manifest, check file transfer")
        pcm = wav_bytes(data) if extension == "flac" else data
        with wave.open(io.BytesIO(pcm)) as clip:
            if (clip.getnchannels(), clip.getsampwidth(), clip.getframerate()) != (1, 2, 16000):
                raise ValueError(f"{key}: expected mono 16 kHz PCM16")
            frames = clip.readframes(30 * 16000 + 1)
        if not 0 < len(frames) <= 960000 or len(frames) % 2:
            raise ValueError(f"{key}: empty, truncated or over 30 seconds")
        path = Path(folder) / f"{key}.pcm"
        path.write_bytes(frames)
        paths[key] = str(path)
    return paths


@task(name="Transcribe clips with Whisper")
def transcribe(weights, paths, scenario):
    model = Model(weights, context_params={"use_gpu": False}, n_threads=4,
                  language="en", no_context=True, temperature=0.0, print_progress=False)
    outputs = {}
    for key, path in paths.items():
        samples = np.fromfile(path, dtype="<i2").astype(np.float32) / 32768
        segments = model.transcribe(samples)
        outputs[key] = " ".join(segment.text.strip() for segment in segments)
    if scenario == "exercise-b":
        outputs.popitem()
    return outputs


@task(name="Reconcile predictions with cases")
def reconcile(references, predictions):
    if predictions.keys() != references.keys():
        raise ValueError(f"Missing prediction IDs: {sorted(references.keys() - predictions.keys())}. "
                         f"Unexpected IDs: {sorted(predictions.keys() - references.keys())}. "
                         "Check adapter output before scoring.")


@flow(name="STT model handoff", flow_run_name="handoff-{scenario}-{package}-{inventory}", log_prints=True)
def handoff(
    scenario: Scenario = "ready",
    package: Literal["zip", "file"] = "zip",
    inventory: Literal["unknown", "clean", "review", "mixed", "per_case"] = "unknown",
):
    tracking = os.environ["MLFLOW_TRACKING_URI"]
    mlflow.set_tracking_uri(tracking)
    experiment = mlflow.set_experiment("STT handoff - development only")
    with mlflow.start_run(experiment_id=experiment.experiment_id, run_name=f"{scenario}-{package}-{inventory}") as run:
        url = f"{tracking}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}"
        print("MLflow run", url)
        mlflow.set_tags({"prefect_run_id": str(flow_run.id), "overlap": "unknown"})
        mlflow.log_params({"scenario": scenario, "package": package, "inventory": inventory, "normalization_version": "demo-v1",
                           "code_sha256": digest(Path(__file__).read_bytes() + Path("mock_evaluation.py").read_bytes()
                                                 + Path("prepare_handoff.py").read_bytes() + Path("overlap.py").read_bytes())})
        with tempfile.TemporaryDirectory() as folder:
            weights = str(Path(folder) / WEIGHTS)
            metadata = check_model(package, weights)
            mlflow.log_params({"model": metadata["model_id"], "weights_sha256": SHA})
            mlflow.log_dict(metadata, "model.json")
            manifest = intake(scenario)
            if manifest is None:
                mlflow.set_tag("decision", "WAITING_FOR_DATA")
                mlflow.log_text(REQUEST, "request.md")
                create_markdown_artifact(key="handoff-request", markdown=REQUEST)
                print("WAITING_FOR_DATA. No score was computed.")
                return {"decision": "WAITING_FOR_DATA"}
            cases = manifest["cases"]
            references = {row["case_id"]: row["reference_text"] for row in cases}
            mlflow.log_params({"dataset": "LibriSpeech dev-clean", "planned_cases": len(cases),
                               "dataset_sha256": digest(json.dumps(manifest, sort_keys=True).encode())})
            mlflow.log_dict(manifest, "dataset.json")
            paths = prepare_audio(cases, scenario, folder)
            decision, eligible = check_overlap(cases, inventory, folder, url, "flac" if scenario == "raw" else "wav")
            if decision in {"BLOCK", "REVIEW", "HOLD"}:
                mlflow.set_tag("decision", f"OVERLAP_{decision}")
                print(f"Gate {decision}: inference and scoring withheld for the full run.")
                return {"decision": decision}
            coverage = ""
            if eligible is not None:
                paths = {key: paths[key] for key in eligible}
                references = {key: references[key] for key in eligible}
                coverage = f"PARTIAL: scoring {len(eligible)} of {len(cases)} clips, PASS only. "
                print(coverage)
            predictions = transcribe(weights, paths, scenario)
            mlflow.log_dict(predictions, "predictions_raw.json")
            reconcile(references, predictions)
            rows, metrics = score(prepare(references, predictions))
            publish(rows, metrics, url, title="Whisper Tiny English development check",
                    scope=coverage + "Provisional agreement with LibriSpeech dev-clean transcripts, one speaker. "
                          "Training overlap unknown. Malaysian performance remains untested. "
                          "[Panayotov et al., LibriSpeech, CC BY 4.0](https://www.openslr.org/12/).",
                    artifact_key="handoff-scorecard")
            mlflow.set_tag("decision", "PARTIAL_DEVELOPMENT" if coverage else "DEVELOPMENT_ONLY")
            return metrics


if __name__ == "__main__":
    handoff.serve(name="stt-handoff-demo")
