"""Local orchestration demo. All text and predictions are fictional."""

import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import jiwer
import mlflow
from prefect import flow, task
from prefect.artifacts import create_markdown_artifact
from prefect.runtime import flow_run

Variant = Literal["baseline", "candidate"]
EXPERIMENT = "Malaysian English - mock evaluation"


@task(name="Load fictional references")
def load_cases():
    return {
        "MY01": "I paid RM50",
        "MY02": "Meet me at KL Sentral",
        "MY03": "We are going to Penang",
        "MY04": "The train leaves at nine",
        "MY05": "Please call me tomorrow",
        "MY06": "It is raining in Ipoh",
    }


@task(name="Simulate STT predictions")
def predict(case_ids, variant):
    outputs = {
        "MY01": "I paid fifteen ringgit" if variant == "baseline" else "I paid fifty ringgit",
        "MY02": "Meet me at KL Central",
        "MY03": "We are going Penang" if variant == "baseline" else "We are going to Penang",
        "MY04": "The train leaves at nine.",
        "MY05": "Please call me again tomorrow" if variant == "baseline" else "Please call me tomorrow",
        "MY06": "it is raining in ipoh",
    }
    if set(outputs) != set(case_ids):
        raise ValueError("Prediction IDs must match the demo cases")
    return outputs


def normalize(text):
    # The demo supports only the one currency expression in its fixtures.
    text = re.sub(r"\brm50\b", "fifty ringgit", text.casefold())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())


@task(name="Normalise both texts")
def prepare(references, predictions):
    return [
        dict(case_id=key, reference_raw=text, prediction_raw=predictions[key],
             reference=normalize(text), prediction=normalize(predictions[key]))
        for key, text in references.items()
    ]


@task(name="Score word and character errors")
def score(rows):
    for row in rows:
        words = jiwer.process_words(row["reference"], row["prediction"])
        row.update(substitutions=words.substitutions, insertions=words.insertions,
                   deletions=words.deletions, wer_pct=round(100 * words.wer, 2))

    references = [row["reference"] for row in rows]
    predictions = [row["prediction"] for row in rows]
    word_count = sum(len(text.split()) for text in references)
    char_error = jiwer.cer([text.replace(" ", "") for text in references],
                           [text.replace(" ", "") for text in predictions])
    metrics = {
        "cases": len(rows),
        "reference_words": word_count,
        "word_errors": sum(row[k] for row in rows for k in ("substitutions", "insertions", "deletions")),
        "wer_pct": round(100 * jiwer.wer(references, predictions), 2),
        "cer_pct": round(100 * char_error, 2),
    }
    return rows, metrics


@task(name="Publish report to MLflow and Prefect")
def publish(rows, metrics, url, title="Mock Malaysian English evaluation",
            scope="Fictional predictions. No audio or trained model was used.",
            artifact_key="mock-stt-scorecard"):
    mlflow.log_metrics(metrics)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "predictions.csv"
        with path.open("w", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        mlflow.log_artifact(str(path))

    lines = [
        f"# {title}",
        scope,
        f"**WER {metrics['wer_pct']}%** ({metrics['word_errors']} errors / "
        f"{metrics['reference_words']} reference words). **CER {metrics['cer_pct']}%** without spaces.",
        "| ID | Normalised reference | Normalised prediction | WER |\n|---|---|---|---:|\n"
        + "\n".join(f"| {r['case_id']} | {r['reference']} | {r['prediction']} | {r['wer_pct']}% |"
                    for r in rows),
        f"[Inspect this run in MLflow]({url})",
    ]
    report = "\n\n".join(lines)
    mlflow.log_text(report, "scorecard.md")
    create_markdown_artifact(key=artifact_key, markdown=report)
    print(report)


@flow(name="Malaysian English mock evaluation", flow_run_name="mock-{variant}", log_prints=True)
def evaluate(variant: Variant = "baseline"):
    tracking = os.environ["MLFLOW_TRACKING_URI"]
    mlflow.set_tracking_uri(tracking)
    experiment = mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(experiment_id=experiment.experiment_id, run_name=f"mock-{variant}") as run:
        url = f"{tracking}/#/experiments/{run.info.experiment_id}/runs/{run.info.run_id}"
        mlflow.set_tags({"prefect_run_id": str(flow_run.id), "data_type": "fictional"})
        references = load_cases()
        mlflow.log_params({
            "variant": variant, "dataset": "mock-v1", "normalization_version": "demo-v1",
            "references_sha256": hashlib.sha256(json.dumps(references, sort_keys=True).encode()).hexdigest(),
            "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        })
        predictions = predict(list(references), variant)
        rows, metrics = score(prepare(references, predictions))
        publish(rows, metrics, url)
        return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["baseline", "candidate", "serve"])
    command = parser.parse_args().command
    if command == "serve":
        evaluate.serve(name="mock-stt-demo")
    else:
        evaluate(command)
