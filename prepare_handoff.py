"""Build a reproducible public development fixture outside Git."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile

import requests

ROOT = Path(".local/handoff")
WEIGHTS = "ggml-tiny.en.bin"
SHA = "921e4cf8686fdd993dcd081a5da5b6c365bfde1162e72b08d75ac75289920b1f"
MODEL_URL = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{WEIGHTS}"
CORPUS = "https://www.openslr.org/resources/12/dev-clean.tar.gz"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare_model():
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / WEIGHTS
    if not path.exists():
        response = requests.get(MODEL_URL, timeout=90)
        response.raise_for_status()
        if digest(response.content) != SHA:
            raise ValueError("Unexpected model checksum")
        path.write_bytes(response.content)
    if digest(path.read_bytes()) != SHA:
        raise ValueError("Local weights differ from published SHA-256")
    model = dict(model_id="whisper-tiny.en", model_revision=SHA, artifact_sha256=SHA,
                 interface_version="whisper.cpp-ggml", access_mode="local", location=WEIGHTS,
                 language="en", audio_format="PCM16 mono 16000 Hz", max_duration_sec=30,
                 decoding_settings={"language": "en", "no_context": True})
    (ROOT / "model.json").write_text(json.dumps(model, indent=2))
    with zipfile.ZipFile(ROOT / "model.zip", "w") as archive:
        archive.write(path, WEIGHTS)
        archive.write(ROOT / "model.json", "model.json")
    print("Verified weights and created demo package", flush=True)


def get_clips():
    # Read only the first chapter needed. Never unpack external archive paths.
    labels, audio = {}, {}
    with requests.get(CORPUS, stream=True, timeout=60) as response:
        response.raise_for_status()
        with tarfile.open(fileobj=response.raw, mode="r|gz") as archive:
            for member in archive:
                if not member.isfile() or member.size > 4_000_000:
                    continue
                name = Path(member.name)
                if name.name.endswith(".trans.txt"):
                    for line in archive.extractfile(member).read().decode().splitlines():
                        key, text = line.split(" ", 1)
                        labels[key] = text
                elif name.suffix == ".flac":
                    audio[name.stem] = archive.extractfile(member).read()
                keys = sorted(audio.keys() & labels.keys())
                if len(keys) >= 4:
                    return [(key, labels[key], audio[key]) for key in keys[:4]]
                if len(audio) > 200:
                    break
    raise ValueError("Missing paired LibriSpeech audio and transcripts")


def wav_bytes(data):
    ffmpeg = shutil.which("ffmpeg") or shutil.which("ffmpeg", path="/opt/homebrew/bin:/usr/local/bin")
    if not ffmpeg:
        raise RuntimeError("Install FFmpeg and make it available to the Prefect runner")
    command = [ffmpeg, "-v", "error", "-nostdin", "-i", "pipe:0",
               "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "-f", "wav", "pipe:1"]
    return subprocess.run(command, input=data, capture_output=True, check=True).stdout


def prepare_audio():
    if (ROOT / "dataset.json").exists():
        return
    rows = []
    for key, text, data in get_clips():
        if not all(part.isdigit() for part in key.split("-")):
            raise ValueError("Invalid corpus identifier")
        wav = wav_bytes(data)
        (ROOT / f"{key}.flac").write_bytes(data)
        (ROOT / f"{key}.wav").write_bytes(wav)
        rows.append(dict(case_id=key, reference_text=text, flac=digest(data), wav=digest(wav)))
    manifest = dict(source=CORPUS, split="EVAL_DEV", verification_status="unverified", cases=rows)
    (ROOT / "dataset.json").write_text(json.dumps(manifest, indent=2))
    print("Prepared", [row["case_id"] for row in rows])


if __name__ == "__main__":
    prepare_model()
    prepare_audio()
