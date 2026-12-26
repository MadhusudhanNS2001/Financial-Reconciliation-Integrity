# Financial Reconciliation Integrity

Independent batch pipeline. Python 3.10 or newer. Synthetic data only is included.

```bash
python -m pip install -r requirements.txt
python main.py --workers 2
```

The default run replays scripted model replies through the same orchestration, schema checks, and output code as live mode. It writes `results.csv` and `summary.json` under a new directory in `outputs/`. An explicit `--output` must point to a directory that does not yet exist. Nonzero exit indicates at least one failed record; inspect its error type in the CSV. `--skip-judge` disables the judge; confirmed discrepancies then default to review.

For a live run, use a Databricks Python script task pointing at `main.py` or run it from a local environment. Set `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_VERSION`, `AZURE_OPENAI_PRIMARY_DEPLOYMENT` and `AZURE_OPENAI_JUDGE_DEPLOYMENT` (unless skipping the judge). Inject `AZURE_OPENAI_API_KEY` via a secret manager. Select your own deployments that support JSON-mode chat completions. Do not write secrets into the repository.

Use `--live --input /path/to/input.csv --output /path/to/new-run-dir`. CSV requires `record_id,report`; quote multiline reports. An optional `--reference` supplies a JSON mapping by record ID matching `data/reference.json`. `--experiment` logs numeric record and batch metrics to the MLflow experiment you select. `--delta-table catalog.schema.table` appends results through an active Spark session with Delta support and write permission. No remote destination is configured by default. Live requests send report text to the endpoint you configure: use only approved inputs and destinations.

The workflow, prompt versions, JSON schemas, metric selection, and rubric are under `configs/`. See [capabilities](docs/capabilities.md) for compatibility boundaries.
