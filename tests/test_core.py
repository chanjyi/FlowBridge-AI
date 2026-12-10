import numpy as np
import pandas as pd
import pytest
from flowbridge.network import build_network,eligible_routes,Scenario,COUNTRIES
from flowbridge.data import generate_transactions,FEATURES,feature_row
from flowbridge.model import train_models,predict,explain_duration
from flowbridge.optimizer import rank_routes
from flowbridge.validation import precheck

@pytest.fixture(scope='module')
def demo():
    df=generate_transactions(1000,seed=42)
    return df,train_models(df,trees=15),build_network()

def test_data_reproducibility(demo):
    d,_,_=demo
    pd.testing.assert_frame_equal(d,generate_transactions(1000,seed=42))
    assert d.timestamp_utc.is_monotonic_increasing
    assert set(d.data_origin)=={'synthetic'}
    assert (d.duration_minutes>0).all() and (d.fee_myr>0).all()
    assert (d.delayed==(d.duration_minutes>180).astype(int)).all()
    assert not set(FEATURES)&{'duration_minutes','fee_myr','delayed','transaction_id','timestamp_utc','route'}

def test_all_corridors(demo):
    _,_,g=demo
    for a in COUNTRIES:
        for b in COUNTRIES:
            if a==b: continue
            paths=eligible_routes(g,a,b)
            assert paths
            for p in paths:
                assert len(p)<=4 and len(p)==len(set(p))
                assert all(g.has_edge(x,y) for x,y in zip(p,p[1:]))
                assert all(g.nodes[x]['role']=='Correspondent' for x in p[1:-1])

def test_temporal_holdout_and_predictions(demo):
    d,m,_=demo
    assert pd.Timestamp(m.metrics['train_end'])<pd.Timestamp(m.metrics['test_start'])
    p=predict(m,d[FEATURES].head(5))
    assert np.isfinite(p.to_numpy()).all()
    assert p.delay_probability.between(0,1).all()
    assert (p.predicted_minutes>0).all()

def test_rank_and_outage(demo):
    _,m,g=demo
    args=(g,m,'MY','DE',10000,'2025-07-01T10:00:00Z')
    normal,features=rank_routes(*args)
    assert normal.objective_score.is_monotonic_increasing
    assert set(normal.route)==set(features)
    stress,_=rank_routes(*args,scenario=Scenario(outage='SG-H',load=2))
    assert not any('SG-H' in r.split(' > ') for r in stress.route)
    empty,_=rank_routes(*args,scenario=Scenario(outage='MY-E'))
    assert empty.empty
    with pytest.raises(ValueError): rank_routes(*args,weights=(0,0,0))
    speed,_=rank_routes(*args,weights=(1,0,0))
    assert speed.predicted_minutes.is_monotonic_increasing
    assert normal.pareto_efficient.any()

def test_explanation(demo):
    d,m,_=demo
    result,meta=explain_duration(m,d[FEATURES].iloc[0].to_dict())
    assert set(result.feature)==set(FEATURES)
    assert np.isfinite(result.effect_minutes).all()
    if meta['method']=='TreeSHAP': assert np.isclose(meta['base_minutes']+result.effect_minutes.sum(),meta['prediction_minutes'],atol=1e-4)
    else: assert 'not SHAP' in meta['method']

def test_xml():
    valid='<Document><CdtTrfTxInf><EndToEndId>DEMO</EndToEndId><IntrBkSttlmAmt Ccy="MYR">1.00</IntrBkSttlmAmt></CdtTrfTxInf></Document>'
    assert precheck(valid)==[]
    assert precheck(valid.replace('1.00','NaN'))
    assert precheck(valid.replace('MYR','xxx'))
    assert precheck('<not-xml')
    assert precheck('<!DOCTYPE foo [<!ENTITY x "bad">]><Document>&x;</Document>')
    assert precheck('x'*100001)

def test_invalid_inputs(demo):
    _,_,g=demo
    with pytest.raises(ValueError): Scenario(load=0)
    with pytest.raises(ValueError): feature_row(g,eligible_routes(g,'MY','DE')[0],-1,'2025-07-01')


# --- Regression tests added in the audit round ---
from flowbridge.network import route_centrality, outage_impact, best_route, HUBS, hub
from flowbridge.model import ood_flags


def test_generator_emits_no_deprecation_warnings():
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('error', DeprecationWarning)
        generate_transactions(150, seed=1)


def test_route_centrality_respects_eligibility(demo):
    _,_,g=demo
    c=route_centrality(g)
    # Endpoints may never act as intermediaries, so their centrality must be exactly zero.
    assert all(v==0 for n,v in c.items() if g.nodes[n]['role']=='Endpoint')
    assert all(0<=v<=1 for v in c.values())
    assert c['US-H']>0
    stressed=route_centrality(g,Scenario(outage='US-H'))
    assert stressed['US-H']==0


def test_outage_impact_and_best_route(demo):
    _,_,g=demo
    for h in HUBS:
        info=outage_impact(g,hub(h))
        assert info['eligible_paths_after']<info['eligible_paths_before']
        assert 0<info['path_diversity_loss']<1
    p=best_route(g,'MY','DE')
    assert p[0]=='MY-E' and p[-1]=='DE-E'
    with pytest.raises(ValueError): outage_impact(g,'XX-H')


def test_ood_flags(demo):
    d,m,g=demo
    normal=d[FEATURES].iloc[0].to_dict()
    assert isinstance(ood_flags(m,normal),list)
    extreme=feature_row(g,eligible_routes(g,'MY','DE')[0],10000,'2025-07-01T10:00Z',scenario=Scenario(load=3,fee_multiplier=3))
    flagged={f['feature'] for f in ood_flags(m,extreme)}
    assert 'load' in flagged
    from flowbridge.data import scenario_outside_training
    assert scenario_outside_training(Scenario())==[]
    assert len(scenario_outside_training(Scenario(load=3,fee_multiplier=2)))==2
