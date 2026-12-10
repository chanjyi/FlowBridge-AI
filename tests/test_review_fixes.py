"""Regression tests for the post-audit review: liquidity consistency, map embedding, banner wording."""
from datetime import date
from pathlib import Path
import numpy as np
import pytest
from streamlit.testing.v1 import AppTest
from flowbridge.data import generate_transactions
from flowbridge.live_map import live_map_html
from flowbridge.network import COUNTRIES, build_network, eligible_routes
from flowbridge.settlement import corridor_amount_limit, liquidity_issues, path_amount_limit

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


def app(page, **payment):
    at = AppTest.from_file(APP, default_timeout=240)
    at.session_state['_payment'] = dict(dict(source='MY', dest='DE', amount=10000., date=date(2025, 3, 4), hour=10, minute=0,
                                             issue='none', transaction=None), **payment)
    at.run(); at.sidebar.selectbox[0].set_value(4000)
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception
    return at


@pytest.mark.parametrize('seed', [42, 7])
def test_generator_respects_liquidity_limits(seed):
    g = build_network(); d = generate_transactions(4000, seed)
    held = [r.transaction_id for r in d.itertuples() if liquidity_issues(g, r.route.split(' > '), r.amount_myr)]
    assert held == []
    assert d.amount_myr.between(100, 250000).all()


def test_path_limit_matches_liquidity_issues():
    g = build_network()
    for a in COUNTRIES:
        for b in COUNTRIES:
            for p in eligible_routes(g, a, b):
                cap = path_amount_limit(g, p)
                if np.isfinite(cap):
                    assert not liquidity_issues(g, p, cap) and liquidity_issues(g, p, cap + 1)
    assert corridor_amount_limit(g, []) == 0.0


def test_live_map_escapes_text():
    doc = live_map_html(build_network(), title='<b>x</b>', caption='"</script>')
    assert '<b>x</b>' not in doc and '"</script>' not in doc


def test_live_map_uses_iframe(monkeypatch):
    import streamlit as st
    from flowbridge.views import common
    calls = []
    monkeypatch.setattr(st, 'iframe', lambda src, height=None, **k: calls.append(height), raising=False)
    common.live_map(build_network(), height=300)
    assert calls == [304]


def test_banner_uses_readable_message_condition():
    at = app('🧭  Route optimizer')
    assert any('clean message' in c.value for c in at.caption)
    assert not any(c.value.endswith('UTC · none') for c in at.caption)


def test_route_offers_largest_supported_amount():
    at = app('🧭  Route optimizer', amount=250000.)
    assert any('largest amount this corridor carries' in e.value for e in at.error)
    [b for b in at.button if b.label.startswith('Use RM')][0].click().run()
    cap = corridor_amount_limit(build_network(), eligible_routes(build_network(), 'MY', 'DE'))
    assert at.session_state['_payment']['amount'] == cap
    assert not at.error and not at.exception


def test_resilience_can_simulate_held_routes():
    at = app('🛡️  Resilience lab', amount=250000.)
    assert any('largest amount' in e.value for e in at.error)
    at.toggle(key='mc_include_held').set_value(True).run()
    assert not at.exception and not at.error
    assert any('Liquidity hold (top route)' in m.value and '>Yes<' in m.value for m in at.markdown)
