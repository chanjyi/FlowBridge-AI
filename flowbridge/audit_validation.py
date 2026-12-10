"""Reproducible independent checks; writes measured results, never selects the app model.

Run: python -m flowbridge.audit_validation --output outputs/independent
Comparative development windows end before each seed's final 20% holdout.
"""
import argparse
import hashlib
import importlib.metadata
import json
import platform
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, average_precision_score, brier_score_loss
from .data import generate_transactions, FEATURES
from .model import chronological_split, make_pipeline, train_models, predict
from .benchmark import model_zoo
from .anomaly import evaluate_detector


def formula_mean(d):
    """Generator-aware reference; not a usable real-world pricing/settlement model."""
    return (d.base_minutes * (.72 + .42 * d.load)
            + 38 * np.maximum(0, d.load * 170 / d.min_capacity - .7)
            + 23 * (d.weekday >= 5) + 18 * ~d.hour_utc.between(7, 16)
            + 55 * (d.message_issue != 'none') + 18 * (d.amount_myr > 50000))


def shifted_outcomes(d, seed):
    """Counterfactual generator: nonlinear congestion, persistent corridor shocks, heavier noise.

    Inputs stay fixed to isolate concept shift; outcomes are freshly simulated.
    This is an intentionally adverse assumption set, not evidence about real payments.
    """
    rng = np.random.default_rng(seed)
    out = d.copy()
    corridor = out.source + '>' + out.destination
    shocks = dict(zip(sorted(corridor.unique()), rng.normal(10, 20, corridor.nunique())))
    congestion = np.maximum(0, out.load * 180 / out.min_capacity - .7)
    dur = (out.base_minutes * (.60 + .55 * out.load) + 80 * congestion ** 2
           + 50 * (out.weekday >= 5) + 25 * ~out.hour_utc.between(7, 16)
           + 80 * (out.message_issue != 'none') + corridor.map(shocks)
           + rng.standard_t(4, len(out)) * 25)
    out['duration_minutes'] = np.maximum(3, dur).round(2)
    out['delayed'] = (out.duration_minutes > 180).astype(int)
    out['fee_myr'] = np.maximum(.1, out.base_fee_myr * 1.3 + out.amount_myr * .00035 + rng.normal(0, 4, len(out))).round(2)
    return out


def subgroup_metrics(test, pred):
    d = test.reset_index(drop=True).copy()
    d['error'] = abs(d.duration_minutes - pred.predicted_minutes)
    d['covered'] = (d.duration_minutes >= pred.minutes_p10) & (d.duration_minutes <= pred.minutes_p90)
    d['corridor'] = d.source + '>' + d.destination
    d['amount_band'] = pd.cut(d.amount_myr, [0, 1000, 10000, 50000, np.inf]).astype(str)
    out = {}
    for key in ('source', 'destination', 'corridor', 'amount_band', 'hops'):
        out[key] = d.groupby(key, observed=True).agg(rows=('error','size'), duration_mae=('error','mean'),
                    interval_coverage=('covered','mean')).reset_index().to_dict('records')
    return out


def paired_development(df, seed):
    development, _ = chronological_split(df)
    blocks = pd.cut(development.timestamp_utc.astype('int64'), 5, labels=False)
    zoo = model_zoo(seed)
    names = ['Random forest (current)', 'LightGBM']
    if 'LightGBM' not in zoo:
        return [{'seed': seed, 'skipped': 'LightGBM unavailable'}]
    rows = []
    for k in range(2, 5):
        tr, va = development[blocks < k], development[blocks == k]
        errors, timings = {}, {}
        for name in names:
            start = time.perf_counter()
            model = make_pipeline(zoo[name][0]()).fit(tr[FEATURES], tr.duration_minutes)
            fit_secs = time.perf_counter() - start
            start = time.perf_counter(); p = model.predict(va[FEATURES]); latency = time.perf_counter() - start
            errors[name] = abs(va.duration_minutes.to_numpy() - p)
            timings[name] = {'fit_seconds': fit_secs, 'batch_inference_seconds': latency}
        delta = errors[names[0]] - errors[names[1]]
        # Daily cluster bootstrap retains within-day dependence in each resample.
        sums = pd.DataFrame({'day':va.timestamp_utc.dt.floor('D').to_numpy(), 'delta':delta}).groupby('day').delta.agg(['sum','count'])
        rng = np.random.default_rng(seed + k)
        indices = rng.integers(0, len(sums), size=(1000, len(sums)))
        boot = sums['sum'].to_numpy()[indices].sum(axis=1) / sums['count'].to_numpy()[indices].sum(axis=1)
        rows.append({'seed':seed, 'fold':k-1, 'train_rows':len(tr), 'validation_rows':len(va),
                     'train_end':str(tr.timestamp_utc.max()), 'validation_start':str(va.timestamp_utc.min()),
                     'validation_end':str(va.timestamp_utc.max()), 'rf_mae':float(errors[names[0]].mean()),
                     'lightgbm_mae':float(errors[names[1]].mean()), 'rf_minus_lightgbm_mae':float(delta.mean()),
                     'paired_daily_bootstrap_95pct':np.quantile(boot,[.025,.975]).tolist(), 'timing':timings})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--rows', type=int, default=12000)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42,7,2026])
    parser.add_argument('--output', type=Path, default=Path('outputs/independent'))
    args = parser.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    result = {'rows':args.rows, 'seeds':args.seeds, 'python':platform.python_version(), 'platform':platform.platform(),
              'packages':{n:importlib.metadata.version(n) for n in ['numpy','pandas','scikit-learn','lightgbm','xgboost','shap','streamlit']},
              'selection_policy':'Keep RF; model comparisons are diagnostic only. Paired comparisons use development windows, not final holdout.',
              'paired_development':[], 'anomaly_tests':[], 'holdout':[]}
    def save():
        (args.output/'validation.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    for seed in args.seeds:
        print(f'Seed {seed}: generating and checking data', flush=True)
        d = generate_transactions(args.rows, seed); tr, te = chronological_split(d)
        digest = hashlib.sha256(d.to_csv(index=False).encode()).hexdigest()
        print(f'Seed {seed}: paired development windows', flush=True)
        result['paired_development'].extend(paired_development(d,seed)); save()
        print(f'Seed {seed}: holdout and distribution shift', flush=True)
        model = train_models(d,seed); p = predict(model, te[FEATURES])
        residual_offset = float((tr.duration_minutes - formula_mean(tr)).median())
        holdout = {'seed':seed, 'dataset_sha256':digest, 'nulls':int(d.isna().sum().sum()),
                   'duplicate_ids':int(d.transaction_id.duplicated().sum()), 'metrics':model.metrics,
                   'generator_aware_reference_mae':float(mean_absolute_error(te.duration_minutes, formula_mean(te)+residual_offset)),
                   'generator_aware_reference_note':'Uses known simulator equation plus training residual median; explicitly not independent real-world validation.'}
        shift = shifted_outcomes(te,seed+100)
        holdout['concept_shift'] = {'duration_mae':float(mean_absolute_error(shift.duration_minutes,p.predicted_minutes)),
            'fee_mae':float(mean_absolute_error(shift.fee_myr,p.predicted_fee_myr)),
            'duration_interval_coverage':float(((shift.duration_minutes.to_numpy()>=p.minutes_p10)&(shift.duration_minutes.to_numpy()<=p.minutes_p90)).mean()),
            'delay_average_precision':float(average_precision_score(shift.delayed,p.delay_probability)),
            'delay_brier':float(brier_score_loss(shift.delayed,p.delay_probability))}
        holdout['subgroups'] = subgroup_metrics(te,p)
        if seed == args.seeds[0]:
            sample_path = Path('data/synthetic_sample.csv')
            sample = pd.read_csv(sample_path,parse_dates=['timestamp_utc'])
            try:
                pd.testing.assert_frame_equal(sample,d.head(len(sample)),check_dtype=False,rtol=1e-10)
                holdout['bundled_sample_matches'] = True
            except AssertionError as exc:
                holdout['bundled_sample_matches'] = False
                holdout['bundled_sample_difference'] = str(exc)[:1000]
        result['holdout'].append(holdout); save()
        for suite in ('extreme','contextual','temporal'):
            for method in ('robust_z','isolation_forest','ensemble'):
                print(f'Seed {seed}: {suite} / {method}',flush=True)
                _,_,metrics = evaluate_detector(d,seed=seed,method=method,suite=suite)
                result['anomaly_tests'].append({'seed':seed,'suite':suite,**metrics}); save()
    print(f'Wrote {args.output / "validation.json"}',flush=True)

if __name__ == '__main__':
    main()
