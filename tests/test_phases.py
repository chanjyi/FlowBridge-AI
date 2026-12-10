"""Regression tests for Phase 2 (advanced ML), Phase 3 (resilience) and Phase 4 (message intelligence)."""
import numpy as np
import pandas as pd
import pytest
from flowbridge.data import generate_transactions, FEATURES, feature_row
from flowbridge.model import train_models, predict, ood_assessment, expected_calibration_error, chronological_split
from flowbridge.network import build_network, eligible_routes, best_route, Scenario
from flowbridge.optimizer import rank_routes, explain_alternatives, backup_route, message_delay_impact


@pytest.fixture(scope='module')
def demo():
    df = generate_transactions(1500, seed=11)
    return df, train_models(df, seed=11, trees=15), build_network()


# ---------------- Phase 2
def test_training_is_row_order_independent():
    df = generate_transactions(600, seed=3)
    a = train_models(df, trees=8).metrics; b = train_models(df.sample(frac=1, random_state=0), trees=8).metrics
    # Parallel forest reductions can differ at floating-point roundoff scale.
    assert a['duration']['mae'] == pytest.approx(b['duration']['mae'], abs=1e-10, rel=0)
    assert a['delay']['pr_auc'] == pytest.approx(b['delay']['pr_auc'], abs=1e-12, rel=0)


def test_calibration_uses_windows_before_test(demo):
    d, m, _ = demo
    c = m.metrics['delay']['calibration']
    assert pd.Timestamp(c['calibration_window_start']) < pd.Timestamp(m.metrics['test_start'])
    assert c['fit_rows'] + c['calibration_rows'] == m.metrics['train_rows']
    for s in c['scores'].values():
        assert 0 <= s['brier'] <= 1 and 0 <= s['ece'] <= 1


def test_intervals_and_predict_columns(demo):
    d, m, _ = demo
    p = predict(m, d[FEATURES].head(50))
    assert {'minutes_p10', 'minutes_p90', 'fee_p10', 'fee_p90', 'delay_probability_raw'} <= set(p.columns)
    assert (p.minutes_p10 <= p.minutes_p90).all() and (p.minutes_p10 >= 0).all()
    assert p.delay_probability.between(0, 1).all()
    for t in ('duration', 'fee'):
        assert 0.5 < m.metrics['intervals'][t]['cqr_coverage'] <= 1


def test_ece_bounds():
    y = np.array([0, 1] * 50); assert expected_calibration_error(y, np.full(100, .5)) < 1e-9
    assert expected_calibration_error(y, y.astype(float)) < 1e-9


def test_multivariate_ood(demo):
    d, m, g = demo
    normal = ood_assessment(m, d[FEATURES].iloc[-1].to_dict())
    weird = feature_row(g, eligible_routes(g, 'MY', 'DE')[0], 10000, '2025-03-03T10:00Z', scenario=Scenario(load=3, fee_multiplier=3))
    assert ood_assessment(m, weird)['multivariate_flag'] and 0 <= normal['multivariate_percentile'] <= 1
    assert m.metrics['ood']['test_flag_rate'] < 0.1


def test_benchmark_compare_and_rolling():
    from flowbridge.benchmark import compare_models, rolling_validation, RouteHeuristic
    df = generate_transactions(1200, seed=5)
    c = compare_models(df, trees=10)
    assert {'Train median (baseline)', 'Route heuristic (baseline)', 'Random forest (current)'} <= set(c.model)
    assert np.isfinite(c.drop(columns='model').to_numpy()).all()
    rf = c.set_index('model').loc['Random forest (current)']
    assert rf.duration_mae < c.set_index('model').loc['Train median (baseline)'].duration_mae
    r = rolling_validation(df, trees=8, n_blocks=5)
    assert len(r) >= 2 and (pd.to_datetime(r.test_start).diff().dropna() > pd.Timedelta(0)).all()
    tr, te = chronological_split(df)
    dur, fee, p = RouteHeuristic().fit(tr).predict(te)
    assert (dur > 0).all() and ((p >= 0) & (p <= 1)).all()


def test_alternatives_and_backup(demo):
    _, m, g = demo
    ranked, _ = rank_routes(g, m, 'MY', 'DE', 10000, '2025-03-03T10:00Z')
    alt = explain_alternatives(ranked)
    assert len(alt) == len(ranked) - 1 and (alt.score_gap >= -1e-12).all() and alt.why_not_chosen.str.len().gt(5).all()
    b = backup_route(ranked)
    if b is not None:
        assert not set(ranked.iloc[0].route.split(' > ')[1:-1]) & set(b.route.split(' > ')[1:-1])


# ---------------- Phase 3
def test_settlement_windows():
    from flowbridge.settlement import wait_until_open, to_clock, liquidity_issues
    mon_09_utc = to_clock('2025-03-03T09:00Z')   # 09:00 UTC = 10:00 in Germany (UTC+1) -> open
    assert wait_until_open(mon_09_utc, 1, 8, 18) == 0
    fri_late = to_clock('2025-03-07T20:00Z')     # Friday 21:00 Germany -> wait to Monday 08:00 (59 h)
    assert wait_until_open(fri_late, 1, 8, 18) == pytest.approx(59 * 60)
    g = build_network()
    assert liquidity_issues(g, ['MY-E', 'GB-H', 'DE-E'], 130_000) and not liquidity_issues(g, ['MY-E', 'GB-H', 'DE-E'], 1_000)


def test_monte_carlo_properties():
    from flowbridge.resilience import simulate_route, summarise_simulation, MCAssumptions
    g = build_network(); p = best_route(g, 'MY', 'DE')
    a = simulate_route(g, p, 10000, '2025-03-04T02:00Z', n=2000, seed=1)
    b = simulate_route(g, p, 10000, '2025-03-04T02:00Z', n=2000, seed=1)
    pd.testing.assert_frame_equal(a, b)
    assert (a.drop(columns='had_exception') >= 0).all().all()
    hi = simulate_route(g, p, 10000, '2025-03-04T02:00Z', n=2000, seed=1, load=2.0)
    assert hi.total_minutes.mean() > a.total_minutes.mean()
    weekend = simulate_route(g, p, 10000, '2025-03-08T02:00Z', n=500, seed=1)
    assert weekend.window_wait.mean() > a.window_wait.mean()
    nowin = simulate_route(g, p, 10000, '2025-03-08T02:00Z', n=500, seed=1, assumptions=MCAssumptions(respect_windows=False))
    assert nowin.window_wait.max() == 0
    s = summarise_simulation(a, 10_000); assert s['on_time_probability'] == 1 and s['p50'] <= s['p90'] <= s['p99']


def test_cascade_and_bottlenecks():
    from flowbridge.resilience import corridor_demand, cascade, bottlenecks, assign_traffic
    g = build_network(); dem = corridor_demand(generate_transactions(800, seed=2))
    _, _, unserved, _ = assign_traffic(g, dem); assert unserved == 0
    tolerant = cascade(g, dem, ['US-H'], alpha=5.0)
    assert tolerant['final_failed'] == ['US-H'] and tolerant['final_unserved_share'] == 0
    fragile = cascade(g, dem, ['US-H'], alpha=0.0)
    assert len(fragile['final_failed']) >= len(tolerant['final_failed'])
    b = bottlenecks(g, dem)
    assert b.stress_index.max() == pytest.approx(100) and (b.stress_index > 0).all()
    assert not any('US-H' in l for l in bottlenecks(g, dem, ['US-H']).link)


# ---------------- Phase 4
def test_schema_is_pinned_and_sample_valid():
    from flowbridge.messages import load_schema, analyse_message, sample_message, SCHEMA_SHA256, SCHEMA_PATH, _sha256
    assert _sha256(SCHEMA_PATH) == SCHEMA_SHA256
    schema, status = load_schema(); assert schema is not None, status
    for src, dst in [('MY', 'DE'), ('SG', 'JP'), ('US', 'IN')]:
        r = analyse_message(sample_message(src, dst))
        assert r['schema_valid'] and r['status'] == 'Pass', r['findings']
    assert analyse_message(sample_message('MY', 'DE', n_tx=3))['status'] == 'Pass'


EXPECTED = {'Missing end-to-end reference': ('Blocked', 'missing_reference', 'Missing reference'),
            'Negative amount': ('Blocked', 'format', 'Amount'), 'Too many decimals': ('Blocked', 'format', 'Amount'),
            'Unsupported currency': ('Blocked', 'format', 'Currency'),
            'Malformed agent identifier': ('Blocked', 'format', 'Agent identification'),
            'NbOfTxs mismatch': ('Blocked', 'format', 'Group header consistency'),
            'Missing debtor name': ('Review', 'none', 'Party transparency'),
            'Weekend settlement date': ('Review', 'none', 'Date / time'),
            'Wrong message version': ('Blocked', 'format', 'Schema / format'),
            'Entity-expansion attack (blocked)': ('Blocked', 'format', 'Parsing / security')}


@pytest.mark.parametrize('name', list(EXPECTED))
def test_defect_classification(name):
    from flowbridge.messages import example_messages, analyse_message
    r = analyse_message(example_messages()[name])
    status, issue, cat = EXPECTED[name]
    assert r['status'] == status and r['model_issue'] == issue and cat in set(r['findings'].category)


def test_message_safety_limits():
    from flowbridge.messages import analyse_message
    assert analyse_message('x' * 100_001)['status'] == 'Blocked'
    ext = '<!DOCTYPE d [<!ENTITY e SYSTEM "file:///etc/passwd">]><Document>&e;</Document>'
    r = analyse_message(ext); assert r['schema_valid'] is None and 'Parsing / security' in set(r['findings'].category)


def test_message_delay_impact(demo):
    _, m, g = demo
    imp = message_delay_impact(g, m, 'MY', 'DE', 10000, '2025-03-04T10:00Z', 'missing_reference')
    assert imp['issue_minutes'] > imp['base_minutes']
    same = message_delay_impact(g, m, 'MY', 'DE', 10000, '2025-03-04T10:00Z', 'none')
    assert same['issue_minutes'] == same['base_minutes']


def test_anomaly_detection_and_reports(demo):
    from flowbridge.anomaly import evaluate_detector, inject_anomalies, ANOMALY_TYPES
    from flowbridge.reports import transaction_brief, message_brief, DISCLAIMER
    from flowbridge.messages import analyse_message, example_messages
    d, m, _ = demo
    inj = inject_anomalies(d.tail(300), frac=.05, seed=1)
    assert set(inj.injected) - {''} == set(ANOMALY_TYPES) and (inj.injected != '').sum() == 15
    det, scored, met = evaluate_detector(d, seed=11, frac=.03)
    assert met['injected'] > 0 and 0 <= met['false_positive_rate'] < .1 and met['pr_auc'] > met['injected'] / met['test_rows']
    row = scored.sort_values('anomaly_score').iloc[-1]
    exp = predict(m, [row[FEATURES].to_dict()]).iloc[0]
    md = transaction_brief(row, row, det.drivers(scored.loc[[row.name]]), exp, 'robust_z')
    assert DISCLAIMER in md and '## 1. Computed facts' in md and 'not verified' in md
    md2 = message_brief(analyse_message(example_messages()['Negative amount']))
    assert 'Blocked' in md2 and 'AM12' in md2


def test_model_zoo_parameters_not_shared():
    from flowbridge.benchmark import model_zoo
    zoo = model_zoo()
    if 'XGBoost' in zoo:
        params = zoo['XGBoost'][0]().get_params()
        assert params.get('max_depth') == 6 and 'num_leaves' not in params
