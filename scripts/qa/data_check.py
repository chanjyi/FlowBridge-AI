import sys, json; sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
from flowbridge.data import generate_transactions, FEATURES, DELAY_THRESHOLD_MINUTES
from flowbridge.network import COUNTRIES, build_network
from flowbridge.settlement import liquidity_issues
d = generate_transactions(12000, 42); g = build_network(); o = {}
o['rows'], o['cols'] = d.shape
o['nulls'] = int(d.isna().sum().sum()); o['dup_ids'] = int(d.transaction_id.duplicated().sum()); o['dup_rows'] = int(d.drop(columns='transaction_id').duplicated().sum())
o['dtypes'] = {c: str(t) for c, t in d.dtypes.items() if c in ('amount_myr','timestamp_utc','hour_utc','weekday','delayed','duration_minutes','fee_myr')}
o['chronological'] = bool(d.timestamp_utc.is_monotonic_increasing); o['span_days'] = float((d.timestamp_utc.max()-d.timestamp_utc.min()).total_seconds()/86400)
o['tz'] = str(d.timestamp_utc.dt.tz)
o['hour_matches_ts'] = bool((d.hour_utc == d.timestamp_utc.dt.hour).all()); o['weekday_matches_ts'] = bool((d.weekday == d.timestamp_utc.dt.weekday).all())
o['send_ccy_ok'] = bool((d.send_currency == d.source.map(lambda c: COUNTRIES[c][1])).all()); o['recv_ccy_ok'] = bool((d.receive_currency == d.destination.map(lambda c: COUNTRIES[c][1])).all())
o['same_country'] = int((d.source == d.destination).sum())
o['amount'] = d.amount_myr.describe(percentiles=[.01,.5,.99]).round(2).to_dict(); o['amount_at_clip_100'] = int((d.amount_myr==100).sum()); o['amount_capped_rows'] = int(d.amount_myr.isin([60000,120000,150000,200000]).sum())
o['duration'] = d.duration_minutes.describe(percentiles=[.01,.5,.99]).round(1).to_dict(); o['duration_min_floor3'] = int((d.duration_minutes==3).sum())
o['fee'] = d.fee_myr.describe(percentiles=[.01,.5,.99]).round(2).to_dict(); o['fee_at_floor'] = int((d.fee_myr<=0.1).sum())
o['delay_label_ok'] = bool((d.delayed == (d.duration_minutes > DELAY_THRESHOLD_MINUTES).astype(int)).all()); o['delay_prevalence'] = round(float(d.delayed.mean()),4)
o['duration_lt_base'] = int((d.duration_minutes < d.base_minutes).sum())
o['liquidity_violations'] = int(sum(bool(liquidity_issues(g, r.split(' > '), a)) for r, a in zip(d.route, d.amount_myr)))
c = d.groupby(['source','destination']).size(); o['corridors'] = int(len(c)); o['corridor_rows_min_max'] = [int(c.min()), int(c.max())]
o['source_share_min_max'] = [round(float(x),4) for x in (d.source.value_counts(normalize=True).min(), d.source.value_counts(normalize=True).max())]
o['issue_share'] = d.message_issue.value_counts(normalize=True).round(4).to_dict()
o['hops_share'] = d.hops.value_counts(normalize=True).sort_index().round(3).to_dict()
d2 = generate_transactions(12000, 42); o['same_seed_identical'] = bool(d.equals(d2)); o['other_seed_differs'] = not generate_transactions(12000, 7).equals(d)
s = pd.read_csv(sys.argv[1] + '/data/synthetic_sample.csv'); o['sample_matches_head20'] = d.head(20).to_csv(index=False) == open(sys.argv[1] + '/data/synthetic_sample.csv').read()
o['corr_duration_base_minutes'] = round(float(np.corrcoef(d.duration_minutes, d.base_minutes)[0,1]),3)
o['corr_fee_base_fee'] = round(float(np.corrcoef(d.fee_myr, d.base_fee_myr)[0,1]),3)
o['fee_vs_amount_corr'] = round(float(np.corrcoef(d.fee_myr, d.amount_myr)[0,1]),3)
print(json.dumps(o, indent=1, default=str))
