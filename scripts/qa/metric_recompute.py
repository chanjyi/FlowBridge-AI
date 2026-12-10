"""Recompute every holdout metric from raw predictions with independent formulas (numpy only where possible)."""
import sys, json; sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
from flowbridge.data import generate_transactions, FEATURES
from flowbridge.model import train_models, chronological_split
d = generate_transactions(12000, 42).sort_values(['timestamp_utc','transaction_id'], kind='stable').reset_index(drop=True)
b = train_models(d, 42); m = b.metrics; tr, te = chronological_split(d, .8); X = te[FEATURES]
yd, yf, yl = te.duration_minutes.to_numpy(), te.fee_myr.to_numpy(), te.delayed.to_numpy()
pd_ = b.duration.predict(X); pf = b.fee.predict(X); p = b.delay.predict_proba(X)[:, 1]; lab = (p >= .5).astype(int)
def ap(y, s):  # step-wise average precision from scratch
    o = np.argsort(-s, kind='mergesort'); y = y[o]; s = s[o]
    tp = np.cumsum(y); k = np.arange(1, len(y) + 1)
    # use threshold groups (ties) like sklearn
    last = np.r_[np.where(np.diff(s))[0], len(y) - 1]
    prec = tp[last] / k[last]; rec = tp[last] / y.sum(); rec_prev = np.r_[0, rec[:-1]]
    return float(np.sum((rec - rec_prev) * prec))
def ece(y, s, bins=10):  # equal-count bins, weighted |obs-mean|
    o = np.argsort(s, kind='mergesort'); chunks = np.array_split(o, bins)
    return float(sum(len(c) / len(s) * abs(y[c].mean() - s[c].mean()) for c in chunks))
tp = int(((lab == 1) & (yl == 1)).sum()); fp = int(((lab == 1) & (yl == 0)).sum()); fn = int(((lab == 0) & (yl == 1)).sum())
prec, rec = tp / (tp + fp), tp / (tp + fn); f1 = 2 * prec * rec / (prec + rec)
mine = {'duration_mae': float(np.mean(np.abs(yd - pd_))), 'duration_rmse': float(np.sqrt(np.mean((yd - pd_) ** 2))),
        'duration_baseline_mae': float(np.mean(np.abs(yd - np.median(tr.duration_minutes)))),
        'fee_mae': float(np.mean(np.abs(yf - pf))), 'fee_rmse': float(np.sqrt(np.mean((yf - pf) ** 2))),
        'precision': prec, 'recall': rec, 'f1': f1, 'average_precision': ap(yl, p), 'brier': float(np.mean((p - yl) ** 2)),
        'baseline_brier': float(np.mean((tr.delayed.mean() - yl) ** 2)), 'prevalence': float(yl.mean())}
cal = b.delay_calibrated; raw_fw = cal.base.predict_proba(X)[:, 1]; pc = cal.predict_proba_1(X)
mine.update({'ece_raw_fit_window_equalcount': ece(yl, raw_fw), 'ece_platt_equalcount': ece(yl, pc),
             'brier_raw_fit_window': float(np.mean((raw_fw - yl) ** 2)), 'brier_platt': float(np.mean((pc - yl) ** 2))})
for t, (yy, key) in {'duration_minutes': (yd, 'duration'), 'fee_myr': (yf, 'fee')}.items():
    lo, hi = b.intervals[t].predict(X); mine[f'{key}_coverage'] = float(((yy >= lo) & (yy <= hi)).mean()); mine[f'{key}_width'] = float(np.mean(hi - lo))
    mine[f'{key}_coverage_lower_miss'] = float((yy < lo).mean()); mine[f'{key}_coverage_upper_miss'] = float((yy > hi).mean())
rep = {'duration_mae': m['duration']['mae'], 'duration_rmse': m['duration']['rmse'], 'duration_baseline_mae': m['duration']['baseline_mae'],
       'fee_mae': m['fee']['mae'], 'fee_rmse': m['fee']['rmse'], 'precision': m['delay']['precision'], 'recall': m['delay']['recall'], 'f1': m['delay']['f1'],
       'average_precision': m['delay']['pr_auc'], 'brier': m['delay']['brier'], 'baseline_brier': m['delay']['baseline_brier'], 'prevalence': m['delay']['test_prevalence'],
       'ece_raw_fit_window_equalcount': m['delay']['calibration']['scores']['raw_fit_window']['ece'], 'ece_platt_equalcount': m['delay']['calibration']['scores']['platt']['ece'],
       'brier_raw_fit_window': m['delay']['calibration']['scores']['raw_fit_window']['brier'], 'brier_platt': m['delay']['calibration']['scores']['platt']['brier'],
       'duration_coverage': m['intervals']['duration']['cqr_coverage'], 'duration_width': m['intervals']['duration']['mean_width'],
       'fee_coverage': m['intervals']['fee']['cqr_coverage'], 'fee_width': m['intervals']['fee']['mean_width']}
rows = [{'metric': k, 'reported': rep.get(k), 'recomputed': v, 'abs_diff': (abs(v - rep[k]) if k in rep else None)} for k, v in mine.items()]
print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f'{x:.6f}'))
from sklearn.metrics import auc, precision_recall_curve
pr, rc, _ = precision_recall_curve(yl, p); print('trapezoidal PR-AUC (for contrast):', round(float(auc(rc, pr)), 6))
