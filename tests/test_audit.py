"""Regression coverage for independently reproduced defects and added diagnostic suites."""
import numpy as np
import pandas as pd
import pytest
from flowbridge.network import build_network, eligible_routes
from flowbridge.messages import analyse_message, sample_message
from flowbridge.settlement import wait_until_open, to_clock, settlement_timeline
from flowbridge.resilience import cascade, assign_traffic, simulate_route, MCAssumptions


def test_unavailable_endpoint_and_non_correspondent_intermediate():
    g = build_network(); g.remove_node('MY-E')
    assert eligible_routes(g,'MY','DE') == []
    g = build_network()
    g.add_node('UNAPPROVED',role='Gateway')
    g.add_edge('MY-E','UNAPPROVED'); g.add_edge('UNAPPROVED','DE-E')
    assert all('UNAPPROVED' not in p for p in eligible_routes(g,'MY','DE'))


def test_invalid_schema_date_blocks():
    r = analyse_message(sample_message().replace('2025-03-04','invalid-date'))
    assert r['schema_valid'] is False and r['status'] == 'Blocked'
    assert r['model_issue'] == 'format'


def test_deep_xml_is_reported_not_raised():
    r = analyse_message('<a>' * 300 + '</a>' * 300)
    assert r['status'] == 'Blocked'


def test_schema_missing_never_passes(monkeypatch):
    import flowbridge.messages as M
    monkeypatch.setattr(M, 'load_schema', lambda: (None,'schema unavailable'))
    r = M.analyse_message(M.sample_message())
    assert r['schema_valid'] is None and r['status'] == 'Review'
    from flowbridge.reports import message_brief
    assert 'not completed' in message_brief(r)
    empty = f'<Document xmlns="{M.NS}"><FIToFICstmrCdtTrf/></Document>'
    assert M.analyse_message(empty)['status'] == 'Blocked'


@pytest.mark.parametrize('time,expected',[
    ('2025-03-07T23:00Z',0),('2025-03-08T01:00Z',0),
    ('2025-03-08T06:00Z',64*60),('2025-03-10T01:00Z',21*60),
    ('2025-03-10T22:00Z',0)])
def test_overnight_windows_follow_opening_day(time,expected):
    assert float(wait_until_open(to_clock(time),0,22,6)) == expected


def test_sender_window_is_respected():
    g=build_network()
    timeline,total=settlement_timeline(g,['MY-E','SG-H','DE-E'],'2025-03-07T16:00Z')
    assert timeline.iloc[0].hop == 'MY-E initiation'
    assert timeline.iloc[0].window_wait_min == 56*60
    assert total >= 56*60


def test_cascade_truncation_matches_final_failures():
    from flowbridge.network import COUNTRIES
    demand={(a,b):1 for a in COUNTRIES for b in COUNTRIES if a!=b}
    g=build_network(); c=cascade(g,demand,['SG-H'],alpha=0,max_rounds=1)
    _,_,unserved,_=assign_traffic(g,demand,c['final_failed'])
    assert c['final_unserved_share'] == pytest.approx(unserved/sum(demand.values()))
    assert c['rounds'][-1]['failed_hubs'] == c['final_failed']
    with pytest.raises(ValueError): cascade(g,demand,['SG-H'],max_rounds=0)


@pytest.mark.parametrize('kwargs',[{'amount':-1},{'n':0},{'n':100001},{'load':float('nan')},{'message_issue':'invalid'}])
def test_simulator_rejects_invalid_inputs(kwargs):
    args=dict(amount=1000,n=10,load=1.0,message_issue='none'); args.update(kwargs)
    with pytest.raises(ValueError): simulate_route(build_network(),['MY-E','SG-H','DE-E'],start='2025-03-04T02:00Z',**args)


def test_mm1_queue_has_zero_wait_mass():
    g=build_network()
    s=simulate_route(g,['MY-E','SG-E'],1000,'2025-03-04T02:00Z',n=20000,seed=4,
                     assumptions=MCAssumptions(respect_windows=False))
    rho=.55*130/g['MY-E']['SG-E']['capacity']
    assert (s.queue==0).mean() == pytest.approx(1-rho,abs=.02)
    assert s.queue.mean() == pytest.approx(g['MY-E']['SG-E']['base_minutes']*rho/(1-rho),rel=.07)


def test_hard_liquidity_constraints():
    from flowbridge.optimizer import rank_routes
    # All graph paths from IN pass through SG-H or GB-H, both below this amount.
    ranked,features=rank_routes(build_network(),None,'IN','DE',250000,'2025-03-04T02:00Z')
    assert ranked.empty and not features and ranked.attrs['rejected_routes']


def test_harder_anomaly_suites_preserve_inputs():
    from flowbridge.data import generate_transactions
    from flowbridge.model import chronological_split
    from flowbridge.anomaly import inject_anomalies, evaluate_detector
    d=generate_transactions(800,seed=1); train,test=chronological_split(d)
    for suite in ('contextual','temporal'):
        a=inject_anomalies(test,frac=.1,seed=2,suite=suite,reference=train)
        b=inject_anomalies(test,frac=.1,seed=2,suite=suite,reference=train)
        pd.testing.assert_frame_equal(a,b)
        assert (a.injected!='').sum() > 0
        assert (a.delayed==(a.duration_minutes>180).astype(int)).all()
        assert a.timestamp_utc.equals(test.timestamp_utc)
        _,_,m=evaluate_detector(d,suite=suite)
        assert m['suite']==suite and 0<=m['observed_flag_rate']<=1


def test_500_usd_benchmark_uses_matching_amount(monkeypatch):
    from flowbridge import research as R
    def rank(*args,**kwargs):
        return pd.DataFrame([{'predicted_fee_myr':1.,'predicted_minutes':10.,'route':'test'}]),{}
    monkeypatch.setattr(R,'rank_routes',rank)
    b=R.benchmark_table(None,None,usd_amount=500)
    assert np.allclose(b.rpw_cost_pct,R.load_rpw().avg_total_cost_pct_usd500)
    with pytest.raises(ValueError): R.benchmark_table(None,None,usd_amount=100)
