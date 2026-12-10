"""Chronological holdout, train-only baselines, calibration, conformal intervals, OOD and local TreeSHAP.

Split design (all chronological, no shuffling):
    train  = earliest ~80% of rows      -> point models (duration, fee, raw delay)
      fit  = earliest ~85% of train     -> calibration base model, quantile models
      cal  = latest  ~15% of train      -> fits the probability calibrator and conformal correction
    test   = latest  ~20% of rows       -> every reported metric
The test window is never used to fit, tune or select anything.
"""
from dataclasses import dataclass, field
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier, HistGradientBoostingRegressor, IsolationForest
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (mean_absolute_error, mean_squared_error, f1_score, precision_score, recall_score,
                             average_precision_score, brier_score_loss, log_loss)
from sklearn.pipeline import Pipeline
from .data import FEATURES, NUMERIC, CATEGORICAL

INTERVAL_LEVEL = 0.80  # nominal coverage of the P10–P90 prediction intervals
CALIBRATION_METHOD = 'platt'  # chosen before looking at test results; isotonic is reported for comparison


@dataclass
class ModelBundle:
    duration: Pipeline
    fee: Pipeline
    delay: Pipeline
    metrics: dict
    train_reference: dict
    train_ranges: dict | None = None
    delay_calibrated: object | None = None
    intervals: dict = field(default_factory=dict)
    ood: object | None = None


def make_pipeline(estimator):
    return Pipeline([('prep', ColumnTransformer([('num', 'passthrough', NUMERIC),
              ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), CATEGORICAL)])), ('est', estimator)])


def chronological_split(df, frac=.8):
    """Split by timestamp so identical timestamps never straddle the boundary."""
    if not 0 < frac < 1 or len(df) < 2 or df.timestamp_utc.isna().any():
        raise ValueError('A split requires valid timestamps, at least two rows and a fraction between 0 and 1')
    d = df.sort_values(['timestamp_utc', 'transaction_id'], kind='stable').reset_index(drop=True)
    cutoff = d.iloc[int(len(d) * frac)]['timestamp_utc']
    return d[d.timestamp_utc < cutoff], d[d.timestamp_utc >= cutoff]


# ------------------------------------------------------------------ calibration
def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p)).reshape(-1, 1)


class CalibratedDelay:
    """Base classifier fitted on the 'fit' window + monotone calibrator fitted on the later 'cal' window."""
    def __init__(self, base, method, calibrator):
        self.base, self.method, self.calibrator = base, method, calibrator

    def predict_proba_1(self, x):
        raw = self.base.predict_proba(x)[:, 1]
        if self.method == 'platt': return self.calibrator.predict_proba(_logit(raw))[:, 1]
        return np.clip(self.calibrator.predict(raw), 0, 1)


def fit_calibrator(raw_cal, y_cal, method):
    if method == 'platt': return LogisticRegression(C=1e4).fit(_logit(raw_cal), y_cal)
    if method == 'isotonic': return IsotonicRegression(out_of_bounds='clip', y_min=0, y_max=1).fit(raw_cal, y_cal)
    raise ValueError('Unknown calibration method')


def expected_calibration_error(y, p, bins=10):
    y, p = np.asarray(y), np.asarray(p)
    edges = np.quantile(p, np.linspace(0, 1, bins + 1)); edges[0], edges[-1] = -np.inf, np.inf
    idx = np.clip(np.searchsorted(edges, p, side='right') - 1, 0, bins - 1)
    return float(sum(abs(y[idx == b].mean() - p[idx == b].mean()) * (idx == b).mean() for b in range(bins) if (idx == b).any()))


def _prob_scores(y, p):
    return {'brier': float(brier_score_loss(y, p)), 'log_loss': float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))),
            'ece': expected_calibration_error(y, p), 'pr_auc': float(average_precision_score(y, p))}


def _reliability(y, p, bins=10):
    from sklearn.calibration import calibration_curve
    obs, pred = calibration_curve(y, p, n_bins=bins, strategy='quantile')
    return {'mean_predicted': [float(x) for x in pred], 'observed_rate': [float(x) for x in obs], 'strategy': 'quantile', 'bins': bins}


# ------------------------------------------------------------------ conformal quantile regression
class ConformalInterval:
    """Split-conformal quantile regression (Romano et al., 2019) for a P10–P90 style interval."""
    def __init__(self, lo, hi, correction):
        self.lo, self.hi, self.correction = lo, hi, correction

    def predict(self, x):
        lo, hi = self.lo.predict(x) - self.correction, self.hi.predict(x) + self.correction
        return np.maximum(lo, 0), np.maximum(hi, np.maximum(lo, 0))


def _quantile_model(q, seed):
    return make_pipeline(HistGradientBoostingRegressor(loss='quantile', quantile=q, max_iter=250, learning_rate=.06,
                                                       max_leaf_nodes=31, min_samples_leaf=20, random_state=seed))


def fit_conformal(fit, cal, target, seed, level=INTERVAL_LEVEL):
    a = (1 - level) / 2
    lo = _quantile_model(a, seed).fit(fit[FEATURES], fit[target])
    hi = _quantile_model(1 - a, seed).fit(fit[FEATURES], fit[target])
    y = cal[target].to_numpy()
    scores = np.maximum(lo.predict(cal[FEATURES]) - y, y - hi.predict(cal[FEATURES]))
    n = len(scores); k = min(n, int(np.ceil((n + 1) * level)))
    return ConformalInterval(lo, hi, float(np.partition(scores, k - 1)[k - 1]))


# ------------------------------------------------------------------ multivariate OOD
class MultivariateOOD:
    """Isolation forest over numeric inputs; flags combinations rarer than the 1st percentile of training rows."""
    def __init__(self, train_numeric, seed):
        self.model = IsolationForest(n_estimators=200, random_state=seed).fit(train_numeric)
        self.train_scores = np.sort(self.model.score_samples(train_numeric))
        self.threshold = float(np.quantile(self.train_scores, .01))

    def score(self, numeric_rows):
        s = self.model.score_samples(numeric_rows)
        pct = np.searchsorted(self.train_scores, s, side='right') / len(self.train_scores)
        return s, pct, s < self.threshold


# ------------------------------------------------------------------ training
def train_models(df, seed=42, trees=70):
    d = df.sort_values(['timestamp_utc', 'transaction_id'], kind='stable').reset_index(drop=True)
    if len(d) < 200: raise ValueError('At least 200 rows required for training')
    train, test = chronological_split(d, .8)
    if min(len(train), len(test)) < 20 or train.delayed.nunique() != 2 or test.delayed.nunique() != 2:
        raise ValueError('Insufficient holdout data or missing delay class')
    fit, cal = chronological_split(train, .85)
    if fit.delayed.nunique() != 2 or cal.delayed.nunique() != 2 or min(len(fit),len(cal)) < 20:
        raise ValueError('Fit and calibration windows must each contain both delay classes and at least 20 rows')
    x, y = train[FEATURES], test[FEATURES]
    opts = dict(n_estimators=trees, max_depth=13, min_samples_leaf=5, random_state=seed, n_jobs=2)
    dur = make_pipeline(RandomForestRegressor(**opts)).fit(x, train.duration_minutes)
    fee = make_pipeline(RandomForestRegressor(**opts)).fit(x, train.fee_myr)
    delay = make_pipeline(RandomForestClassifier(**opts)).fit(x, train.delayed)
    p = delay.predict_proba(y)[:, 1]; label = (p >= .5).astype(int)
    base_p = float(train.delayed.mean()); base_label = np.full(len(test), int(base_p >= .5))

    # Calibration: base model on 'fit', calibrator on 'cal', scored on 'test'.
    cal_base = make_pipeline(RandomForestClassifier(**opts)).fit(fit[FEATURES], fit.delayed)
    raw_cal, raw_test = cal_base.predict_proba(cal[FEATURES])[:, 1], cal_base.predict_proba(y)[:, 1]
    calibrated = {m: CalibratedDelay(cal_base, m, fit_calibrator(raw_cal, cal.delayed, m)) for m in ('platt', 'isotonic')}
    yt = test.delayed.to_numpy()
    cal_scores = {'raw_full_train': _prob_scores(yt, p), 'raw_fit_window': _prob_scores(yt, raw_test)}
    cal_scores.update({m: _prob_scores(yt, c.predict_proba_1(y)) for m, c in calibrated.items()})
    chosen = calibrated[CALIBRATION_METHOD]; p_cal = chosen.predict_proba_1(y)

    # Conformal P10–P90 intervals.
    intervals = {t: fit_conformal(fit, cal, t, seed) for t in ('duration_minutes', 'fee_myr')}
    def interval_metrics(target, ci):
        yv = test[target].to_numpy(); lo, hi = ci.predict(y)
        raw_lo, raw_hi = ci.lo.predict(y), ci.hi.predict(y)
        return {'nominal': INTERVAL_LEVEL, 'cqr_coverage': float(((yv >= lo) & (yv <= hi)).mean()),
                'qr_coverage_uncorrected': float(((yv >= raw_lo) & (yv <= raw_hi)).mean()),
                'mean_width': float((hi - lo).mean()), 'conformal_correction': ci.correction}

    ood = MultivariateOOD(train[NUMERIC].to_numpy(), seed)
    _, _, test_flags = ood.score(test[NUMERIC].to_numpy())

    def reg_metrics(actual, pred, base):
        return {'mae': float(mean_absolute_error(actual, pred)), 'rmse': float(np.sqrt(mean_squared_error(actual, pred))),
                'baseline_mae': float(mean_absolute_error(actual, np.full(len(actual), base))),
                'baseline_rmse': float(np.sqrt(mean_squared_error(actual, np.full(len(actual), base))))}
    metrics = {'data_origin': 'synthetic', 'train_rows': len(train), 'test_rows': len(test),
               'train_end': str(train.timestamp_utc.max()), 'test_start': str(test.timestamp_utc.min()),
               'duration': reg_metrics(test.duration_minutes, dur.predict(y), train.duration_minutes.median()),
               'fee': reg_metrics(test.fee_myr, fee.predict(y), train.fee_myr.median()),
               'delay': {'f1': float(f1_score(test.delayed, label, zero_division=0)),
                         'precision': float(precision_score(test.delayed, label, zero_division=0)),
                         'recall': float(recall_score(test.delayed, label, zero_division=0)),
                         'pr_auc': float(average_precision_score(test.delayed, p)),
                         'brier': float(brier_score_loss(test.delayed, p)),
                         'baseline_f1': float(f1_score(test.delayed, base_label, zero_division=0)),
                         'baseline_pr_auc': float(test.delayed.mean()),
                         'baseline_brier': float(brier_score_loss(test.delayed, np.full(len(test), base_p))),
                         'test_prevalence': float(test.delayed.mean()), 'threshold': .5,
                         # Holdout reliability diagrams (evaluation only).
                         'reliability': _reliability(yt, p),
                         'reliability_fit_window': _reliability(yt, raw_test),
                         'reliability_calibrated': _reliability(yt, p_cal),
                         'calibration': {'method_used_in_app': CALIBRATION_METHOD, 'fit_rows': len(fit), 'calibration_rows': len(cal),
                                         'calibration_window_start': str(cal.timestamp_utc.min()), 'scores': cal_scores}},
               'intervals': {'duration': interval_metrics('duration_minutes', intervals['duration_minutes']),
                             'fee': interval_metrics('fee_myr', intervals['fee_myr'])},
               'ood': {'method': 'IsolationForest on numeric inputs, flag below training 1st percentile',
                       'test_flag_rate': float(test_flags.mean())}}
    ref = {c: train[c].median() if c in NUMERIC else train[c].mode().iloc[0] for c in FEATURES}
    # Central 98% of training values: a simple, transparent marginal out-of-distribution reference.
    ranges = {c: (float(train[c].quantile(.01)), float(train[c].quantile(.99))) for c in NUMERIC}
    return ModelBundle(dur, fee, delay, metrics, ref, ranges, chosen, intervals, ood)


def ood_flags(bundle, features):
    """List numeric inputs outside the central 98% of training data (extrapolation warning, not a hard limit)."""
    if not bundle.train_ranges: return []
    flags = []
    for c, (lo, hi) in bundle.train_ranges.items():
        v = float(features[c])
        if v < lo or v > hi: flags.append({'feature': c, 'value': v, 'train_p01': lo, 'train_p99': hi})
    return flags


def ood_assessment(bundle, features):
    """Marginal flags plus multivariate isolation-forest percentile for one feature row."""
    out = {'marginal': ood_flags(bundle, features), 'multivariate_percentile': None, 'multivariate_flag': False}
    if bundle.ood is not None:
        _, pct, flag = bundle.ood.score(np.array([[float(features[c]) for c in NUMERIC]]))
        out['multivariate_percentile'], out['multivariate_flag'] = float(pct[0]), bool(flag[0])
    return out


def predict(bundle, features):
    x = pd.DataFrame(features)[FEATURES]
    # 'Raw' is the same base classifier before calibration, so raw vs calibrated is a like-for-like comparison.
    cal = bundle.delay_calibrated
    raw = (cal.base if cal else bundle.delay).predict_proba(x)[:, 1]
    out = pd.DataFrame({'predicted_minutes': bundle.duration.predict(x),
                        'predicted_fee_myr': bundle.fee.predict(x),
                        'delay_probability': cal.predict_proba_1(x) if cal else raw,
                        'delay_probability_raw': raw})
    if bundle.intervals:
        out['minutes_p10'], out['minutes_p90'] = bundle.intervals['duration_minutes'].predict(x)
        out['fee_p10'], out['fee_p90'] = bundle.intervals['fee_myr'].predict(x)
    return out


def explain_duration(bundle, row):
    """Aggregate SHAP values by original field. If unavailable, label sensitivity fallback."""
    x = pd.DataFrame([row])[FEATURES]; pipe = bundle.duration
    try:
        import shap
        prep = pipe.named_steps['prep']; est = pipe.named_steps['est']
        transformed = prep.transform(x); explainer = shap.TreeExplainer(est)
        values = np.asarray(explainer.shap_values(transformed)).reshape(-1)
        names = list(NUMERIC)
        encoder = prep.named_transformers_['cat']
        for f, categories in zip(CATEGORICAL, encoder.categories_): names.extend([f] * len(categories))
        result = pd.DataFrame({'feature': names, 'effect_minutes': values}).groupby('feature', as_index=False).sum()
        base = float(np.asarray(explainer.expected_value).reshape(-1)[0]); pred = float(pipe.predict(x)[0])
        if not np.isclose(base + result.effect_minutes.sum(), pred, atol=1e-4): raise ValueError('SHAP additivity check failed')
        return result.sort_values('effect_minutes', key=abs, ascending=False), {'method': 'TreeSHAP', 'base_minutes': base, 'prediction_minutes': pred}
    except Exception as exc:
        pred = float(pipe.predict(x)[0]); effects = []
        for c in FEATURES:
            alt = x.copy(); alt[c] = bundle.train_reference[c]
            effects.append({'feature': c, 'effect_minutes': pred - float(pipe.predict(alt)[0])})
        return pd.DataFrame(effects).sort_values('effect_minutes', key=abs, ascending=False), {'method': 'One-feature replacement sensitivity (not SHAP; non-additive)', 'prediction_minutes': pred, 'warning': str(exc)}
