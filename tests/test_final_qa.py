"""Regression tests from the final independent QA review (10 December 2026)."""
import itertools
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from flowbridge.data import generate_transactions, DELAY_THRESHOLD_MINUTES, FEATURES
from flowbridge.messages import analyse_message, example_messages, sample_message, MAX_BYTES
from flowbridge.model import train_models, predict
from flowbridge.network import COUNTRIES, HUBS, Scenario, build_network, endpoint, hub
from flowbridge.optimizer import rank_routes, backup_route, SCALES
from flowbridge.reports import md_cell, message_brief
from flowbridge.research import g20_target_points, load_targets
from flowbridge.resilience import cascade, corridor_demand, simulate_route
from flowbridge.settlement import liquidity_issues, wait_until_open, to_clock, institution_window, UTC_OFFSET_HOURS

APP = str(Path(__file__).resolve().parents[1] / 'app.py')
TS = pd.Timestamp('2025-03-04T10:00Z')


@pytest.fixture(scope='module')
def bundle():
    return train_models(generate_transactions(2000, 42), 42, 20)


def app(page, **payment):
    at = AppTest.from_file(APP, default_timeout=240)
    at.session_state['_payment'] = dict(dict(source='MY', dest='DE', amount=10000., date=date(2025, 3, 4), hour=10, minute=0,
                                             issue='none', transaction=None), **payment)
    at.run(); at.sidebar.selectbox[0].set_value(4000)
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception
    return at


# ---------------------------------------------------------------- routing (P0)
@pytest.mark.parametrize('src,dst', [('MY', 'DE'), ('IN', 'US'), ('JP', 'AU'), ('DE', 'PH')])
def test_recommended_routes_always_valid(bundle, src, dst):
    g = build_network()
    for amount, outage, w in itertools.product([100, 60001, 150001, 250000], [None, 'SG-H', 'HK-H'], [(50, 30, 20), (1, 0, 0)]):
        r, _ = rank_routes(g, bundle, src, dst, amount, TS, w, Scenario(outage=outage))
        for route in r.get('route', []):
            p = route.split(' > ')
            assert len(set(p)) == len(p) and 1 <= len(p) - 1 <= 3 and p[0] == endpoint(src) and p[-1] == endpoint(dst)
            assert all(g.has_edge(a, b) for a, b in zip(p, p[1:]))
            assert all(g.nodes[x]['role'] == 'Correspondent' for x in p[1:-1]) and outage not in p
            assert not liquidity_issues(g, p, amount)
        if len(r):
            v = r[list(SCALES)].to_numpy()
            assert list(r.pareto_efficient) == [not any((o <= x).all() and (o < x).any() for o in v) for x in v]
            if w == (1, 0, 0):
                assert r.iloc[0].predicted_minutes == r.predicted_minutes.min()
            b = backup_route(r)
            if b is not None:
                assert not set(b.route.split(' > ')[1:-1]) & set(r.iloc[0].route.split(' > ')[1:-1])


def test_route_page_compares_with_next_best_not_worst():
    at = app('🧭  Route optimizer')
    deltas = ' '.join(str(m.delta) for m in at.metric)
    assert 'vs next-best' in deltas and 'least-preferred' not in deltas
    assert any('Next-best eligible route' in m.value for m in at.markdown)
    assert any('Across all' in c.value and 'eligible paths' in c.value for c in at.caption)


def test_raw_delay_probability_uses_the_calibrated_base_model(bundle):
    g = build_network()
    from flowbridge.data import feature_row
    row = feature_row(g, ['MY-E', 'SG-H', 'DE-E'], 10000, TS, 'none')
    out = predict(bundle, [row]).iloc[0]
    x = pd.DataFrame([row])[FEATURES]
    assert out.delay_probability_raw == pytest.approx(bundle.delay_calibrated.base.predict_proba(x)[0, 1])
    assert out.delay_probability == pytest.approx(bundle.delay_calibrated.predict_proba_1(x)[0])


# ---------------------------------------------------------------- XML security and validation (P0)
@pytest.mark.parametrize('xml', [
    '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><Document>&x;</Document>',
    '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><Document>&b;</Document>',
    '<?xml version="1.0"?><!DOCTYPE d SYSTEM "http://127.0.0.1:9/x.dtd"><Document/>',
    '<Document>' + 'a' * (MAX_BYTES + 1) + '</Document>', '<a>' * 5000 + '</a>' * 5000, '', b'<Document>\xff</Document>'])
def test_hostile_xml_is_blocked(xml):
    assert analyse_message(xml)['status'] == 'Blocked'


def test_all_eleven_examples_have_expected_outcomes():
    expected = {'Valid fictional message': 'Pass', 'Missing debtor name': 'Review', 'Weekend settlement date': 'Review'}
    ex = example_messages('MY', 'DE')
    assert len(ex) == 11
    for name, xml in ex.items():
        assert analyse_message(xml)['status'] == expected.get(name, 'Blocked'), name


def test_xml_text_cannot_inject_markdown_into_briefs():
    assert md_cell('[x](https://e.example) | <b>') == '\\[x\\](https://e.example) \\| \\<b\\>'
    xml = sample_message('MY', 'DE').replace('Ccy="EUR"', 'Ccy="[x](https://e.example)|"')
    brief = message_brief(analyse_message(xml))
    assert '| Extracted currency | \\[x\\](https://e.example)\\| |' in brief


def test_message_caption_hides_invalid_currency_text():
    at = app('🧾  Message intelligence')
    xml = at.text_area[0].value.replace('Ccy="EUR"', 'Ccy="[x](https://e.example)"')
    at.text_area[0].set_value(xml).run()
    [b for b in at.button if b.label == 'Validate & classify'][0].click().run()
    captions = ' '.join(c.value for c in at.caption)
    assert 'invalid or missing currency code' in captions and 'e.example' not in captions


# ---------------------------------------------------------------- executive facts (P0 misleading results)
def test_executive_summary_reports_the_worst_single_hub_cascade():
    g = build_network(); dem = corridor_demand(generate_transactions(4000, 42))
    unserved = {hub(h): cascade(g, dem, [hub(h)], 1.0)['final_unserved_share'] for h in HUBS}
    worst = max(unserved, key=lambda h: (unserved[h], h))
    at = app('📈  Executive summary')
    text = ' '.join(m.value for m in at.markdown)
    assert f'most damaging single-hub failure is {worst}' in text


def test_g20_bullets_come_from_the_targets_csv():
    pts = {p['label']: p for p in g20_target_points()}
    t = load_targets()
    one_hour = t[t.target.str.contains('within one hour')].iloc[0]
    assert pts['Retail: % delivered within 1 hour']['real'] == float(one_hour.latest_kpi_value.rstrip('%'))
    assert pts['Retail: % delivered within 1 hour']['target'] == 75.0
    assert len(pts) == 5 and all(p['target'] is not None and p['real'] is not None for p in pts.values())


# ---------------------------------------------------------------- data quality (P1)
def test_synthetic_data_invariants():
    d = generate_transactions(4000, 42)
    assert d.isna().sum().sum() == 0 and not d.transaction_id.duplicated().any()
    assert d.timestamp_utc.is_monotonic_increasing and str(d.timestamp_utc.dt.tz) == 'UTC'
    assert (d.hour_utc == d.timestamp_utc.dt.hour).all() and (d.weekday == d.timestamp_utc.dt.weekday).all()
    assert (d.send_currency == d.source.map(lambda c: COUNTRIES[c][1])).all()
    assert (d.receive_currency == d.destination.map(lambda c: COUNTRIES[c][1])).all()
    assert (d.delayed == (d.duration_minutes > DELAY_THRESHOLD_MINUTES)).all()
    assert (d.source != d.destination).all() and d.amount_myr.between(100, 250000).all() and (d.fee_myr >= .1).all()
    assert generate_transactions(4000, 42).equals(d)


# ---------------------------------------------------------------- resilience (P1)
@pytest.mark.parametrize('node,ts,hours', [('MY-E', '2025-03-07T16:00Z', 56), ('MY-E', '2025-03-04T02:00Z', 0), ('MY-E', '2025-03-04T11:00Z', 13),
                                           ('US-H', '2025-03-04T04:00Z', 7), ('DE-E', '2025-03-09T23:00Z', 8)])
def test_operating_window_waits(node, ts, hours):
    g = build_network(); op, cl = institution_window(g, node)
    assert wait_until_open(to_clock(pd.Timestamp(ts)), UTC_OFFSET_HOURS[g.nodes[node]['country']], op, cl) == hours * 60


def test_monte_carlo_reproducible_and_additive():
    g = build_network(); p = ['MY-E', 'SG-H', 'DE-E']
    a = simulate_route(g, p, 10000, '2025-03-07T16:00Z', 500, 1.0, 'none', 42)
    assert a.equals(simulate_route(g, p, 10000, '2025-03-07T16:00Z', 500, 1.0, 'none', 42))
    comp = [c for c in a.columns if c not in ('total_minutes', 'had_exception')]
    assert np.allclose(a[comp].sum(axis=1), a.total_minutes) and (a[comp] >= 0).all().all()


# ---------------------------------------------------------------- UI fixes (P2)
def test_font_is_bundled_not_fetched_from_google():
    from flowbridge.ui_theme import CSS
    assert 'fonts.googleapis' not in CSS and 'app/static/fonts/inter-latin-wght-normal.woff2' in CSS
    root = Path(__file__).resolve().parents[1] / 'static' / 'fonts'
    assert (root / 'inter-latin-wght-normal.woff2').stat().st_size > 10000 and (root / 'Inter-OFL-1.1.txt').exists()


def test_world_bank_attribution_visible_next_to_benchmark_chart():
    at = app('🔬  Research & benchmarks')
    assert any('Remittance Prices Worldwide' in c.value and 'CC BY 4.0' in c.value for c in at.caption)


def test_single_eligible_route_is_not_shown_twice():
    at = app('🧭  Route optimizer', amount=200000.)
    assert any('Only one eligible route' in i.value for i in at.info)
    assert not any('Next-best eligible route' in m.value for m in at.markdown)
