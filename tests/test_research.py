"""Phase 5 tests: benchmark data integrity, provenance, comparisons and the conceptual Nexus overlay."""
import pytest
from flowbridge.data import generate_transactions
from flowbridge.model import train_models
from flowbridge.network import build_network, COUNTRIES
from flowbridge import research as R


@pytest.fixture(scope='module')
def demo():
    df = generate_transactions(800, seed=4)
    return df, train_models(df, seed=4, trees=10), build_network()


def test_rpw_data_integrity():
    rpw = R.load_rpw()
    assert len(rpw) == 29 and not rpw.duplicated(['source', 'destination']).any()
    assert set(rpw.source) | set(rpw.destination) <= set(COUNTRIES)
    assert (rpw.source != rpw.destination).all()
    assert rpw.avg_total_cost_pct_usd200.between(0, 30).all() and rpw.avg_total_cost_pct_usd500.between(0, 30).all()
    # Cost per dollar falls with amount in every corridor (fixed fees spread over more value).
    assert (rpw.avg_total_cost_pct_usd500 <= rpw.avg_total_cost_pct_usd200).all()
    assert rpw.source_url.str.startswith('https://remittanceprices.worldbank.org/corridor/').all()
    assert set(rpw.quarter) == {'2025Q3'}


def test_provenance_documented():
    text = (R.BENCH_DIR / 'SOURCES.md').read_text(encoding='utf-8')
    assert 'Creative Commons Attribution 4.0' in text and 'remittanceprices.worldbank.org' in text
    assert R.RPW_ATTRIBUTION.startswith('The World Bank, Remittance Prices Worldwide')
    t = R.load_targets(); assert {'Cost', 'Speed', 'Transparency'} <= set(t.area) and t.source.notna().all()
    inf = R.load_infrastructure(); assert set(inf.market) == set(COUNTRIES)
    assert set(inf[inf.nexus_status_dec_2026.str.startswith('Member')].market) == set(R.NEXUS_MEMBERS)


def test_target_summary_consistent():
    s = R.rpw_target_summary()
    assert s['corridors'] == 29 and s['min_pct'] <= s['median_pct'] <= s['max_pct']
    assert s['share_above_5pct'] <= s['share_above_3pct'] <= 1


def test_benchmark_table(demo):
    _, m, g = demo
    bt = R.benchmark_table(g, m)
    assert len(bt) == 29 and bt.simulated_fee_pct.gt(0).all() and bt.simulated_minutes.gt(0).all()
    assert bt.attrs['amount_myr'] == 200 * R.ILLUSTRATIVE_MYR_PER_USD
    assert bt.nexus_member_pair.sum() == sum(1 for r in R.load_rpw().itertuples() if r.source in R.NEXUS_MEMBERS and r.destination in R.NEXUS_MEMBERS)


def test_simulated_kpis(demo):
    d, _, _ = demo
    k = R.simulated_g20_kpis(d)
    assert 0 <= k['within_1h'] <= k['within_1_business_day'] <= 1 and k['small_payment_rows'] > 0


def test_nexus_overlay(demo):
    _, _, g = demo
    gn = R.nexus_network(g)
    assert R.GATEWAY in gn and R.GATEWAY not in g  # original graph untouched
    assert all(gn.has_edge(f'{m}-E', R.GATEWAY) and gn.has_edge(R.GATEWAY, f'{m}-E') for m in R.NEXUS_MEMBERS)
    assert not gn.has_edge('DE-E', R.GATEWAY)
    assert R.nexus_path('MY', 'IN') == ['MY-E', R.GATEWAY, 'IN-E'] and R.nexus_path('MY', 'DE') is None
    weekend = R.compare_nexus(g, 'MY', 'IN', 2000, '2025-03-08T10:00Z', n=500, seed=1)
    assert weekend['nexus'] and weekend['nexus']['p50'] < weekend['correspondent']['p50']
    assert weekend['sims']['Nexus-style IPS link'].window_wait.max() == 0  # 24/7 hops never wait for windows
    assert R.compare_nexus(g, 'MY', 'IN', 50_000, '2025-03-04T02:00Z', n=50)['nexus'] is None
    assert 'members' in R.compare_nexus(g, 'MY', 'DE', 2000, '2025-03-04T02:00Z', n=50)['nexus_reason']
