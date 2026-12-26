import csv
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from statistics import mean
from uuid import uuid4

import yaml
from jsonschema import Draft202012Validator
from src.pipeline.workflow import WorkflowParser
from src.prompts.renderer import PromptRenderer
from src.utils.json_utils import parse_json_response

ROOT = Path(__file__).resolve().parents[1]


def resource(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError('Invalid resource path')
    return path


def load(name):
    path = resource(name)
    text = path.read_text(encoding='utf-8')
    return json.loads(text) if path.suffix == '.json' else yaml.safe_load(text)


def schema(name):
    spec = load(name)
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


class Model:
    def __init__(self, profile, scripted=None):
        self.scripted = scripted
        if scripted is None:
            from openai import AzureOpenAI
            self.client = AzureOpenAI(azure_endpoint=os.environ[profile['endpoint_env']],
                                     api_key=os.environ[profile['key_env']],
                                     api_version=os.environ[profile['version_env']],
                                     timeout=60, max_retries=2)
            self.deployment = os.environ[profile['deployment_env']]

    def generate(self, record_id, prompt_name, rendered):
        if self.scripted is not None:
            return self.scripted[record_id][prompt_name]
        reply = self.client.chat.completions.create(
            model=self.deployment, response_format={'type': 'json_object'},
            messages=[{'role': 'system', 'content': rendered['instruction']},
                      {'role': 'user', 'content': rendered['payload']}])
        return parse_json_response(reply.choices[0].message.content or '')


class PipelineOrchestrator:
    def __init__(self, config, prompt_lookup, operations):
        self.workflow = WorkflowParser.parse(config)
        self.operations = operations
        self.declared = {}
        self.contracts = {}
        self.templates = {}
        self.renderer = PromptRenderer()
        for step in self.workflow.pipeline:
            if step.type == 'operation':
                if step.operation not in operations:
                    raise ValueError('Unregistered operation')
                continue
            if step.type not in ('chain', 'prompt'):
                raise ValueError('Unsupported workflow step')
            for unit in step.steps if step.type == 'chain' else [step.config]:
                stage = unit['prompt']
                if stage in self.declared:
                    raise ValueError('Duplicate prompt step')
                self.declared[stage] = unit
                self.contracts[stage] = schema(unit['schema'])
                for route in unit.get('routes', ['default']):
                    self.templates[(stage, route)] = prompt_lookup(stage, route, unit.get('version'))

    def execute_prompt(self, stage, context, step_config=None):
        spec = step_config or self.declared[stage]
        if spec.get('requires') and not context.get(spec['requires']):
            return context
        judge = spec.get('judge', False)
        if judge and context['skip_judge']:
            return context
        route = context.get('route', 'default') if 'routes' in spec else 'default'
        template, version = self.templates[(stage, route)]
        model = context['judge_model'] if judge else context['model']
        data = {'report': context['input']['report'], 'previous_output': context.get('processed_output'),
                'proposed': context['stages'].get('identify'), 'eligible': context.get('accepted'),
                'reference': context.get('reference') if judge else None}
        instruction = self.renderer.render(template, {'schema': json.dumps(self.contracts[stage].schema),
                                                      'rubric': context['rubric']}, prompt_name=stage)
        payload = model.generate(context['id'], stage, {'instruction': instruction, 'payload': json.dumps(data)})
        self.contracts[stage].validate(payload)
        context['processed_output'] = payload
        context['stages'][stage] = payload
        context['prompt_versions'][stage] = version
        return context

    def execute_chain(self, steps, context):
        for step in steps:
            if not step.get('prompt'):
                raise KeyError('Chain step is missing its prompt')
            context = self.execute_prompt(step['prompt'], context, step_config=step)
        return context

    def execute(self, context):
        for step in self.workflow.pipeline:
            if step.type == 'operation':
                context = self.operations[step.operation](context, step.config or {})
            elif step.type == 'chain':
                context = self.execute_chain(step.steps, context)
            else:
                context = self.execute_prompt(step.config['prompt'], context, step_config=step.config)
        return context['result'], context['prompt_versions']


def read_records(path, spec, limit):
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        names = {spec['id_column'], spec['text_column']}
        if not names <= set(reader.fieldnames or []):
            raise ValueError('Input columns do not match dataset configuration')
        records, seen = [], set()
        for raw in reader:
            key = (raw[spec['id_column']] or '').strip()
            if not key or key in seen or None in raw:
                raise ValueError('Malformed row or duplicate record identifier')
            seen.add(key)
            records.append((key, raw[spec['text_column']] or ''))
            if limit and len(records) >= limit:
                break
        if not records:
            raise ValueError('No input records')
        return records


def execute_records(engine, records, models, judge_model, refs, rubric, workers, skip_judge):
    def process(work):
        alias, (key, report) = work
        ctx = {'id': key, 'input': {'report': report}, 'metadata': {}, 'stages': {}, 'prompt_versions': {},
               'model': models[alias], 'judge_model': judge_model, 'skip_judge': skip_judge,
               'reference': refs.get(key), 'rubric': rubric}
        row = {'record_id': key, 'model': alias}
        try:
            result, versions = engine.execute(ctx)
            return {**row, 'status': 'completed', 'result': result, 'prompt_versions': versions}
        except Exception as exc:
            return {**row, 'status': 'failed', 'error_type': type(exc).__name__}
    work = [(alias, record) for alias in models for record in records]
    if workers == 1:
        return list(map(process, work))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(process, work))


def publish(rows, output, metrics_config, tracking=None, target=None):
    written = []
    for row in rows:
        written.append({**row, 'run_id': output.name})
    summary = {}
    for alias in sorted({row['model'] for row in rows}):
        group = [row for row in rows if row['model'] == alias]
        completed = [row for row in group if row['status'] == 'completed']
        summary[alias] = {'records_processed': len(completed), 'records_failed': len(group) - len(completed)}
        for metric in metrics_config['metrics']:
            values = [r['result'].get(metric) for r in completed]
            values = [v for v in values if type(v) in (int, float)]
            if values:
                summary[alias]['mean_' + metric] = mean(values)
    output.mkdir(parents=True, exist_ok=False)
    flat = [{**r, 'result': json.dumps(r.get('result'), allow_nan=False),
             'prompt_versions': json.dumps(r.get('prompt_versions')), 'error_type': r.get('error_type')} for r in written]
    fields = ['run_id', 'record_id', 'model', 'status', 'result', 'prompt_versions', 'error_type']
    with (output / 'results.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(flat)
    (output / 'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    if target:
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){2}', target):
            raise ValueError('Use an explicit catalog.schema.table destination')
        from pyspark.sql import SparkSession
        spark = SparkSession.getActiveSession()
        if spark is None:
            raise RuntimeError('Delta output requires an active Spark session')
        frame = spark.createDataFrame([[r.get(k) for k in fields] for r in flat], ', '.join(k + ' STRING' for k in fields))
        frame.write.format('delta').mode('append').saveAsTable(target)
    if tracking:
        import mlflow
        mlflow.set_experiment(tracking)
        with mlflow.start_run(run_name=output.name):
            for alias, vals in summary.items():
                mlflow.log_metrics({f'{alias}.{k}': v for k, v in vals.items()})
            for step, row in enumerate(rows):
                if row['status'] == 'completed':
                    mlflow.log_metrics({f"{row['model']}.record.{k}": row['result'][k]
                                        for k in metrics_config['metrics'] if type(row['result'].get(k)) in (int, float)}, step=step)
    return summary


def run_id():
    return 'run-' + uuid4().hex[:12]
