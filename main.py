import argparse
from pathlib import Path
from src.runtime import Model, PipelineOrchestrator, execute_records, load, publish, read_records, resource, run_id
from src.domain import operations
from src.prompts.registry import PromptRegistry


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--skip-judge', action='store_true')
    parser.add_argument('--input', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--experiment')
    parser.add_argument('--delta-table')
    args = parser.parse_args()
    if args.workers < 1 or args.limit < 0:
        parser.error('Workers must be positive and limit nonnegative')
    if args.input and not args.live:
        parser.error('Custom input requires live inference; offline uses the included examples')
    config = load('configs/workflow.yaml')
    registry = PromptRegistry(load('configs/prompts/registry.yaml'))
    engine = PipelineOrchestrator(config, registry.get, operations)
    fixture = None if args.live else load('data/scripted.json')
    models = {name: Model(profile, None if fixture is None else fixture[name]) for name,profile in config['models'].items()}
    judge = None if args.skip_judge else Model(config['judge_model'], None if fixture is None else fixture['judge'])
    records = read_records(args.input or resource('data/examples.csv'), config['dataset'], args.limit)
    refs = load('data/reference.json') if args.input is None else {}
    if args.reference:
        import json
        refs = json.loads(args.reference.read_text(encoding='utf-8'))
    rows = execute_records(engine, records, models, judge, refs, load('configs/rubric.yaml'), args.workers, args.skip_judge)
    summary = publish(rows, args.output or Path('outputs') / run_id(), load('configs/metrics.yaml'), args.experiment, args.delta_table)
    print(summary)
    return int(any(row['status'] == 'failed' for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
