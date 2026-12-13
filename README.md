# Malaysian English speech-to-text evaluation

This project designs a repeatable way to evaluate speech recognition for Malaysian English speakers.
The first proof of concept will compare transcriptions of human recordings and matched synthetic speech.

## Project status

The project is in the design phase. The [solution design](docs/STT-Evaluation-Design.md)
covers sample selection, reference quality, scoring, data lineage and evaluation workflows.
Its scorecard contains illustrative results.

## Local setup

Install Git, Python 3, pre-commit and Gitleaks. From the repository root, run

```sh
pre-commit install
pre-commit run --all-files
```

Place machine-specific instructions in AGENTS.local.md. Keep recordings, datasets,
model weights and generated evaluation outputs out of Git.
