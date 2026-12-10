"""UI regression tests: every page renders without exceptions, and chart builders return valid figures."""
from pathlib import Path
import pytest
from flowbridge import charts
from flowbridge.data import generate_transactions
from flowbridge.model import train_models
from flowbridge.network import build_network
from flowbridge.optimizer import rank_routes

APP = str(Path(__file__).resolve().parents[1] / 'app.py')
PAGES = ['🌐  Overview', '📈  Executive summary', '🧭  Route optimizer', '🕸️  Network intelligence', '⚡  Scenario lab',
         '🛡️  Resilience lab', '🧾  Message intelligence', '🔬  Research & benchmarks', '📊  Model evaluation']


@pytest.mark.parametrize('page', PAGES)
def test_page_renders(page):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    at.sidebar.selectbox[0].set_value(4000)  # smallest dataset keeps the test fast
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def test_scenario_extrapolation_warning():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=300)
    at.run(); at.sidebar.selectbox[0].set_value(4000)
    at.sidebar.radio[0].set_value('⚡  Scenario lab').run()
    fee = [s for s in at.slider if s.label == 'Base fee multiplier'][0]
    fee.set_value(2.0).run()
    assert any('Extrapolation' in w.value for w in at.warning)


def _page(name):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=300)
    at.run(); at.sidebar.selectbox[0].set_value(4000)
    at.sidebar.radio[0].set_value(name).run()
    return at


def test_message_page_blocks_bad_amount():
    at = _page('🧾  Message intelligence')
    at.text_area[0].set_value(at.text_area[0].value.replace('10000.00', '-5')).run()
    [b for b in at.button if b.label == 'Validate & classify'][0].click().run()
    assert not at.exception
    assert any('Blocked' in m.value for m in at.markdown)


def test_message_page_valid_example_passes():
    at = _page('🧾  Message intelligence')
    [b for b in at.button if b.label == 'Validate & classify'][0].click().run()
    assert not at.exception and any('>Pass<' in m.value for m in at.markdown)


def test_evaluation_buttons_run():
    at = _page('📊  Model evaluation')
    for label in ('Run model-family comparison', 'Run rolling-origin validation'):
        [b for b in at.button if b.label == label][0].click().run()
        assert not at.exception, [e.value for e in at.exception]


def test_resilience_controls():
    at = _page('🛡️  Resilience lab')
    at.toggle[0].set_value(False).run()
    [s for s in at.slider if s.label.startswith('Spare capacity')][0].set_value(3.0).run()
    assert not at.exception and not at.error


def test_chart_builders():
    df = generate_transactions(600, seed=3); g = build_network(); m = train_models(df, trees=10)
    ranked, _ = rank_routes(g, m, 'MY', 'DE', 10000, '2025-03-03T10:00Z')
    figs = [charts.network_map(g, df), charts.network_map(g), charts.flow_sankey(df),
            charts.tradeoff_scatter(ranked),
            charts.route_map(g, ranked.iloc[0].route.split(' > '), outage='US-H', alt_path=ranked.iloc[-1].route.split(' > '))]
    for f in figs:
        assert len(f.data) > 0
    assert len(figs[-1].frames) > 0  # animated payment pulse
    sankey = figs[2].data[0]
    assert sum(sankey.link.value) > 0


def test_research_page_nexus_controls():
    at = _page('🔬  Research & benchmarks')
    sel = [s for s in at.selectbox if s.label == 'Initiation time (UTC)'][0]
    sel.set_value('Sat 10:00').run()
    [n for n in at.number_input if n.label == 'Per-payment cap (RM)'][0].set_value(1000.0).run()  # below amount -> not eligible
    assert not at.exception and any('Not eligible' in m.value for m in at.markdown)


def test_live_map_html_is_self_contained():
    from flowbridge.live_map import live_map_html, land_rings
    from flowbridge.network import build_network
    h = live_map_html(build_network(), route=['MY-E', 'SG-H', 'DE-E'], mode='route', title='t')
    assert '<canvas' in h and 'requestAnimationFrame' in h and 'prefers-reduced-motion' in h
    assert 'http://' not in h.replace('http://www.w3.org', '') and 'cdn' not in h.lower()
    assert len(land_rings()) > 50 and all(abs(a[0] - b[0]) <= 180 for r in land_rings() for a, b in zip(r, r[1:]))
