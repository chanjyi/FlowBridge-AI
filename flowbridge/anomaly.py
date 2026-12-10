"""Phase 4 anomaly detection on synthetic, already-completed transactions (post-settlement monitoring).

Three detectors are compared, all fitted on the training window only:
  * isolation_forest – multivariate, on robustly scaled features;
  * robust_z – largest per-feature distance from the training median in IQR units (interpretable);
  * ensemble – mean of the two scores expressed as training percentiles.
robust_z is the default: it won on two seeds, but note the injected anomalies are single-feature extremes,
which favour per-feature rules; unusual *combinations* of normal values would favour the isolation forest. Because the
synthetic data contain no labelled anomalies, labelled anomalies of known types are injected into the later
test window to measure detection quality, including false positives on clean records.

Outputs are statistical outliers in fictional data. They are NOT fraud, AML or sanctions findings.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score
from .model import chronological_split

A_FEATURES = ['log_amount', 'amount_corridor_z', 'duration_ratio', 'fee_excess', 'hour_utc', 'weekend']
FEATURE_TEXT = {'log_amount': 'amount size', 'amount_corridor_z': 'amount unusual for this corridor',
                'duration_ratio': 'duration vs route base time', 'fee_excess': 'fee above route-implied fee',
                'hour_utc': 'initiation hour', 'weekend': 'weekend initiation'}
ANOMALY_TYPES = ('fee_spike', 'stalled_payment', 'unusual_size')
Z_FEATURES = ['amount_corridor_z', 'log_amount', 'duration_ratio', 'fee_excess']  # hour/weekend are not outliers on their own


class AnomalyDetector:
    def fit(self, train, seed=42, flag_rate=0.02):
        if not 0<flag_rate<1: raise ValueError('Training flag-rate target must lie between 0 and 1')
        self.fee_slope, self.fee_intercept = np.polyfit(train.amount_myr, train.fee_myr - train.base_fee_myr, 1)
        la = np.log(train.amount_myr)
        g = pd.DataFrame({'c': train.source + '>' + train.destination, 'la': la}).groupby('c').la
        self.corr_mean, self.corr_std = g.mean().to_dict(), g.std().fillna(la.std()).clip(lower=.1).to_dict()
        self.global_mean, self.global_std = float(la.mean()), float(la.std())
        x = self.features(train)
        self.median, self.iqr = x.median(), (x.quantile(.75) - x.quantile(.25)).replace(0, 1)
        self.model = IsolationForest(n_estimators=300, random_state=seed).fit(self._scaled(x))
        self.train_if = np.sort(-self.model.score_samples(self._scaled(x)))  # higher = more anomalous
        self.train_z = np.sort(self._robust_z(x))
        self.train_scores = np.sort(self._raw_scores(x)[self.method])
        self.threshold = float(np.quantile(self.train_scores, 1 - flag_rate)); self.flag_rate = flag_rate
        return self

    def __init__(self, method='robust_z'):
        if method not in ('isolation_forest', 'robust_z', 'ensemble'): raise ValueError('Unknown method')
        self.method = method

    def _scaled(self, x): return (x - self.median) / self.iqr

    def _robust_z(self, x): return self._scaled(x)[Z_FEATURES].abs().max(axis=1).to_numpy()

    def _raw_scores(self, x):
        iso = -self.model.score_samples(self._scaled(x)); z = self._robust_z(x)
        pct = lambda v, ref: np.searchsorted(ref, v, side='right') / len(ref)
        return {'isolation_forest': iso, 'robust_z': z, 'ensemble': (pct(iso, self.train_if) + pct(z, self.train_z)) / 2}

    def features(self, df):
        corr = df.source + '>' + df.destination
        la = np.log(df.amount_myr)
        mu = corr.map(self.corr_mean).fillna(self.global_mean); sd = corr.map(self.corr_std).fillna(self.global_std)
        return pd.DataFrame({'log_amount': la, 'amount_corridor_z': (la - mu) / sd,
                             'duration_ratio': df.duration_minutes / df.base_minutes,
                             'fee_excess': df.fee_myr - df.base_fee_myr - (self.fee_slope * df.amount_myr + self.fee_intercept),
                             'hour_utc': df.hour_utc, 'weekend': (df.weekday >= 5).astype(int)}, index=df.index)

    def score(self, df):
        s = self._raw_scores(self.features(df))[self.method]
        pct = np.searchsorted(self.train_scores, s, side='right') / len(self.train_scores)
        return pd.DataFrame({'anomaly_score': s, 'train_percentile': pct, 'flagged': s > self.threshold}, index=df.index)

    def drivers(self, row_df, top=3):
        """Robust z-scores (distance from training median in IQRs) — which inputs look unusual."""
        z = ((self.features(row_df).iloc[0] - self.median) / self.iqr).abs().sort_values(ascending=False)
        return [(FEATURE_TEXT[k], float(v)) for k, v in z.head(top).items()]


def inject_anomalies(df, frac=0.015, seed=0, suite='extreme', reference=None):
    """Copy of df with labelled synthetic anomalies (column 'injected' = type or '')."""
    if not 0<frac<1 or len(df)<3 or not df.index.is_unique: raise ValueError('At least three uniquely indexed rows and a fraction between 0 and 1 required')
    if suite not in ('extreme','contextual','temporal'): raise ValueError('Unknown anomaly suite')
    rng = np.random.default_rng(seed); d = df.copy(); d['injected'] = ''
    count=min(len(d)-1,max(3,int(len(d)*frac)))
    idx = rng.choice(d.index.to_numpy(), size=count, replace=False)
    if suite!='extreme':
        if reference is None: raise ValueError('Harder suites require training-only reference data')
        if suite=='contextual':
            # Ordinary marginal ratios assigned contrary to initiation load: conditional inconsistency.
            # Fixed training quantiles, never chosen using detector scores or test labels.
            low,high=(reference.duration_minutes/reference.base_minutes).quantile([.3,.8])
            load_mid=reference.load.median()
            for i in idx:
                ratio=high if d.loc[i,'load']<load_mid else low
                d.loc[i,'duration_minutes']=round(float(d.loc[i,'base_minutes']*ratio),2)
                d.loc[i,'injected']='contextual_duration'
        else:
            # Consecutive observations in one corridor: moderate drift, not individually extreme.
            corr=d.source+'>'+d.destination
            chosen=corr.value_counts().idxmax()
            candidates=d[corr==chosen].sort_values('timestamp_utc').index.to_numpy()
            count=min(count,len(candidates))
            start=int(rng.integers(0,len(candidates)-count+1))
            idx=candidates[start:start+count]
            shift=float(reference.duration_minutes.std()*.35)
            d.loc[idx,'duration_minutes']=(d.loc[idx,'duration_minutes']+shift).round(2)
            d.loc[idx,'injected']='corridor_drift'
        d['delayed']=(d.duration_minutes>180).astype(int)
        return d
    types = np.array(ANOMALY_TYPES)[np.arange(len(idx)) % len(ANOMALY_TYPES)]
    for i, t in zip(idx, types):
        if t == 'fee_spike': d.loc[i, 'fee_myr'] = round(float(d.loc[i, 'fee_myr']) * rng.uniform(3, 6), 2)
        elif t == 'stalled_payment':
            d.loc[i, 'duration_minutes'] = round(float(d.loc[i, 'duration_minutes']) + rng.uniform(600, 1800), 2)
            d.loc[i, 'delayed'] = 1
        else:
            d.loc[i, 'amount_myr'] = float(rng.uniform(400_000, 1_500_000)); d.loc[i, 'hour_utc'] = int(rng.integers(0, 4))
        d.loc[i, 'injected'] = t
    return d


def evaluate_detector(df, seed=42, frac=0.015, flag_rate=0.02, method='robust_z', suite='extreme'):
    """Fit on the training window, score the injected test window, report detection and false-positive rates."""
    train, test = chronological_split(df.sort_values(['timestamp_utc', 'transaction_id'], kind='stable'), .8)
    det = AnomalyDetector(method).fit(train, seed, flag_rate)
    t = inject_anomalies(test, frac, seed, suite=suite, reference=train); s = det.score(t)
    y = (t.injected != '').to_numpy(); flagged = s.flagged.to_numpy(); k = int(y.sum())
    top_k = np.argsort(-s.anomaly_score.to_numpy())[:k]
    metrics = {'data_origin': 'synthetic', 'method': method, 'suite':suite, 'test_rows': len(t), 'injected': k, 'flag_rate_target': flag_rate,
               'observed_flag_rate':float(flagged.mean()),'average_precision_definition':'sklearn average_precision_score (not trapezoidal PR area)',
               'pr_auc': float(average_precision_score(y, s.anomaly_score)), 'precision_at_k': float(y[top_k].mean()),
               'recall_at_threshold': float(flagged[y].mean()), 'precision_at_threshold': float(y[flagged].mean()) if flagged.any() else 0.0,
               'false_positive_rate': float(flagged[~y].mean()), 'flagged': int(flagged.sum()),
               'recall_by_type': {a: float(flagged[(t.injected == a).to_numpy()].mean()) for a in sorted(set(t.injected)-{''})}}
    return det, t.assign(**s), metrics


def compare_detectors(df, seed=42, frac=0.015, flag_rate=0.02, suite='extreme'):
    rows = []
    for m in ('isolation_forest', 'robust_z', 'ensemble'):
        _, _, r = evaluate_detector(df, seed, frac, flag_rate, m, suite)
        rows.append({'method': m, **{k: v for k, v in r.items() if k not in ('recall_by_type', 'data_origin', 'method')},
                     **{f'recall_{k}': v for k, v in r['recall_by_type'].items()}})
    return pd.DataFrame(rows)
