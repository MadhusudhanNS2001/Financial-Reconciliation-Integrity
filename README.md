# Financial Reconciliation Integrity

An independent batch evaluation pipeline for financial reconciliation integrity using LLMs. It replays scripted model replies through the same orchestration, schema checks, and output code as live mode — with full Azure OpenAI JSON-mode support, synthetic data, and configurable rubrics.

## Features

- **Batch evaluation** of financial reconciliation integrity using LLM outputs
- **Scripted replay mode** for reproducible, offline evaluation
- **Azure OpenAI JSON-mode** integration for structured outputs
- **Schema validation & rubric-based scoring** via configurable configs
- **Synthetic dataset** included for testing and development
- **Delta Lake integration** — append results through an active Spark session
- **MLflow experiment logging** for numeric record and batch metrics

## Prerequisites

- Python 3.10 or newer
- An Azure OpenAI account with deployments that support JSON-mode chat completions
- *(Optional)* Active Spark session with Delta Lake support
- *(Optional)* MLflow tracking server

## Installation

```bash
python -m pip install -r requirements.txt
