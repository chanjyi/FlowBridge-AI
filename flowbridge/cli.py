import argparse
import json
from pathlib import Path
from .data import generate_transactions
from .model import train_models


def main():
    p = argparse.ArgumentParser(description='Generate synthetic data and evaluate FlowBridge models')
    p.add_argument('--rows', type=int, default=12000); p.add_argument('--seed', type=int, default=42)
    p.add_argument('--trees', type=int, default=70); p.add_argument('--output', type=Path, default=Path('outputs'))
    p.add_argument('--advanced', action='store_true',
                   help='Also run model-family comparison, rolling validation and multi-seed stability (slower)')
    p.add_argument('--seeds', type=int, nargs='+', default=[42, 7, 2026], help='Seeds for --advanced stability check')
    args = p.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    d = generate_transactions(args.rows, args.seed); b = train_models(d, args.seed, args.trees)
    d.to_csv(args.output / 'synthetic_transactions.csv', index=False)
    (args.output / 'evaluation.json').write_text(json.dumps(b.metrics, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(b.metrics, indent=2))
    if args.advanced:
        from .benchmark import compare_models, rolling_validation, seed_stability
        comp = compare_models(d, args.seed, args.trees)
        adv = {'data_origin': 'synthetic', 'rows': args.rows, 'seed': args.seed,
               'note': 'Fixed hyperparameters, chronological holdout; synthetic data only, not real-world accuracy.',
               'model_comparison': comp.to_dict(orient='records'), 'missing_libraries': comp.attrs['missing_libraries'],
               'rolling_validation': rolling_validation(d, args.seed).to_dict(orient='records'),
               'seed_stability': seed_stability(tuple(args.seeds), args.rows, args.trees).to_dict(orient='records')}
        (args.output / 'advanced_evaluation.json').write_text(json.dumps(adv, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({k: adv[k] for k in ('model_comparison', 'seed_stability')}, indent=2))


if __name__ == '__main__': main()
