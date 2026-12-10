"""Phase 2 benchmarking: model family comparison, rolling-origin validation and seed stability.

All hyperparameters are fixed in advance (no tuning on the holdout). Every score is on synthetic data.
"""
import time
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier, HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.metrics import mean_absolute_error, mean_squared_error, average_precision_score, brier_score_loss
from .data import FEATURES, generate_transactions
from .model import make_pipeline, chronological_split, expected_calibration_error, train_models


def _optional(name):
    try:
        return __import__(name)
    except Exception:
        return None


def model_zoo(seed=42, trees=70):
    """name -> (regressor factory, classifier factory). Missing optional libraries are skipped and reported."""
    zoo = {'Random forest (current)': (
        lambda: RandomForestRegressor(n_estimators=trees, max_depth=13, min_samples_leaf=5, random_state=seed, n_jobs=2),
        lambda: RandomForestClassifier(n_estimators=trees, max_depth=13, min_samples_leaf=5, random_state=seed, n_jobs=2)),
        'HistGradientBoosting (sklearn)': (
        lambda: HistGradientBoostingRegressor(max_iter=300, learning_rate=.05, max_leaf_nodes=31, random_state=seed),
        lambda: HistGradientBoostingClassifier(max_iter=300, learning_rate=.05, max_leaf_nodes=31, random_state=seed))}
    xgb = _optional('xgboost')
    if xgb:
        xgb_params = dict(n_estimators=300, max_depth=6, learning_rate=.05, subsample=.8, colsample_bytree=.8, random_state=seed, n_jobs=2)
        zoo['XGBoost'] = (lambda p=xgb_params: xgb.XGBRegressor(**p), lambda p=xgb_params: xgb.XGBClassifier(eval_metric='logloss', **p))
    lgb = _optional('lightgbm')
    if lgb:
        lgb_params = dict(n_estimators=300, learning_rate=.05, num_leaves=31, subsample=.8, subsample_freq=1,
                          colsample_bytree=.8, random_state=seed, n_jobs=2, verbose=-1)
        zoo['LightGBM'] = (lambda p=lgb_params: lgb.LGBMRegressor(**p), lambda p=lgb_params: lgb.LGBMClassifier(**p))
    return zoo


def missing_libraries():
    return [n for n in ('xgboost', 'lightgbm') if _optional(n) is None]


class RouteHeuristic:
    """Non-ML baseline from route attributes only: duration ∝ base minutes, fee = base fee + median markup,
    delay probability = training delay rate within base-minute deciles."""
    def fit(self, train):
        self.ratio = float((train.duration_minutes / train.base_minutes).median())
        self.markup = float((train.fee_myr - train.base_fee_myr).median())
        self.edges = np.unique(np.quantile(train.base_minutes, np.linspace(0, 1, 11)))
        bins = np.clip(np.searchsorted(self.edges, train.base_minutes, side='right') - 1, 0, len(self.edges) - 2)
        self.rates = pd.Series(train.delayed.to_numpy()).groupby(bins).mean().reindex(range(len(self.edges) - 1)).fillna(train.delayed.mean()).to_numpy()
        return self

    def predict(self, x):
        bins = np.clip(np.searchsorted(self.edges, x.base_minutes, side='right') - 1, 0, len(self.edges) - 2)
        return x.base_minutes.to_numpy() * self.ratio, x.base_fee_myr.to_numpy() + self.markup, self.rates[bins]


def _score(test, dur, fee, prob):
    y = test.delayed.to_numpy()
    return {'duration_mae': float(mean_absolute_error(test.duration_minutes, dur)),
            'duration_rmse': float(np.sqrt(mean_squared_error(test.duration_minutes, dur))),
            'fee_mae': float(mean_absolute_error(test.fee_myr, fee)),
            'delay_pr_auc': float(average_precision_score(y, prob)), 'delay_brier': float(brier_score_loss(y, prob)),
            'delay_ece': expected_calibration_error(y, prob)}


def _fit_family(train, test, reg, clf):
    t0 = time.perf_counter()
    d = make_pipeline(reg()).fit(train[FEATURES], train.duration_minutes)
    f = make_pipeline(reg()).fit(train[FEATURES], train.fee_myr)
    c = make_pipeline(clf()).fit(train[FEATURES], train.delayed)
    secs = time.perf_counter() - t0
    x = test[FEATURES]
    return {**_score(test, d.predict(x), f.predict(x), c.predict_proba(x)[:, 1]), 'fit_seconds': round(secs, 2)}


def compare_models(df, seed=42, trees=70):
    """Same chronological holdout for every family, plus median and route-heuristic baselines."""
    train, test = chronological_split(df.sort_values(['timestamp_utc', 'transaction_id'], kind='stable'), .8)
    rows = []
    med = {'duration': train.duration_minutes.median(), 'fee': train.fee_myr.median(), 'p': train.delayed.mean()}
    rows.append({'model': 'Train median (baseline)', **_score(test, np.full(len(test), med['duration']), np.full(len(test), med['fee']),
                                                               np.full(len(test), med['p'])), 'fit_seconds': 0.0})
    h = RouteHeuristic().fit(train)
    rows.append({'model': 'Route heuristic (baseline)', **_score(test, *h.predict(test)), 'fit_seconds': 0.0})
    for name, (reg, clf) in model_zoo(seed, trees).items():
        rows.append({'model': name, **_fit_family(train, test, reg, clf)})
    out = pd.DataFrame(rows)
    out.attrs.update({'train_rows': len(train), 'test_rows': len(test), 'missing_libraries': missing_libraries()})
    return out


def rolling_validation(df, seed=42, trees=40, n_blocks=6):
    """Expanding-window, rolling-origin evaluation over equal-length time blocks (first two blocks seed training)."""
    d = df.sort_values(['timestamp_utc', 'transaction_id'], kind='stable').reset_index(drop=True)
    t0, t1 = d.timestamp_utc.min(), d.timestamp_utc.max()
    edges = [t0 + (t1 - t0) * i / n_blocks for i in range(n_blocks + 1)]
    inner = pd.DatetimeIndex(edges[1:-1]).tz_convert('UTC').tz_localize(None).to_numpy()
    block = np.clip(np.searchsorted(inner, d.timestamp_utc.dt.tz_convert('UTC').dt.tz_localize(None).to_numpy(), side='right'), 0, n_blocks - 1)
    reg, clf = model_zoo(seed, trees)['Random forest (current)']
    rows = []
    for k in range(2, n_blocks):
        train, test = d[block < k], d[block == k]
        if test.delayed.nunique() < 2 or len(test) < 20: continue
        rf = _fit_family(train, test, reg, clf)
        h = RouteHeuristic().fit(train); hs = _score(test, *h.predict(test))
        rows.append({'fold': k - 1, 'train_rows': len(train), 'test_rows': len(test),
                     'test_start': str(test.timestamp_utc.min().date()), 'test_end': str(test.timestamp_utc.max().date()),
                     'prevalence': float(test.delayed.mean()), 'rf_duration_mae': rf['duration_mae'], 'heuristic_duration_mae': hs['duration_mae'],
                     'median_duration_mae': float(mean_absolute_error(test.duration_minutes, np.full(len(test), train.duration_minutes.median()))),
                     'rf_fee_mae': rf['fee_mae'], 'rf_delay_pr_auc': rf['delay_pr_auc'], 'rf_delay_brier': rf['delay_brier']})
    return pd.DataFrame(rows)


def seed_stability(seeds=(42, 7, 2026), rows=12000, trees=70):
    """Regenerate data and retrain per seed; spread shows sensitivity to simulation randomness."""
    out = []
    for s in seeds:
        m = train_models(generate_transactions(rows, s), s, trees).metrics
        out.append({'seed': s, 'duration_mae': m['duration']['mae'], 'fee_mae': m['fee']['mae'], 'delay_pr_auc': m['delay']['pr_auc'],
                    'delay_brier_raw': m['delay']['brier'], 'delay_brier_calibrated': m['delay']['calibration']['scores']['platt']['brier'],
                    'duration_interval_coverage': m['intervals']['duration']['cqr_coverage'], 'test_prevalence': m['delay']['test_prevalence']})
    return pd.DataFrame(out)
