"""Rank fictional eligible routes with user-selected trade-off weights."""
import numpy as np
import pandas as pd
from .network import Scenario, eligible_routes
from .data import feature_row
from .model import predict
from .settlement import liquidity_issues

# Fixed scales keep scores comparable across scenarios; lower score is better.
SCALES={'predicted_minutes':180.,'predicted_fee_myr':50.,'delay_probability':1.}

def rank_routes(g,bundle,source,dest,amount,timestamp,weights=(1,1,1),scenario=Scenario(),message_issue='none', require_liquidity=True):
    if not np.isfinite(amount) or amount <= 0: raise ValueError('Amount must be positive and finite')
    if pd.isna(pd.Timestamp(timestamp)): raise ValueError('Initiation timestamp is required')
    w=np.asarray(weights,dtype=float)
    if w.shape!=(3,) or not np.isfinite(w).all() or (w<0).any() or w.sum()<=0: raise ValueError('Provide three nonnegative weights with at least one positive weight')
    w=w/w.sum(); paths=eligible_routes(g,source,dest,scenario)
    rejected=[]
    if require_liquidity:
        accepted=[]
        for path in paths:
            issues=liquidity_issues(g,path,amount)
            if issues: rejected.append({'route':' > '.join(path),'reason':'; '.join(f"{i['where']} limit RM {i['limit_myr']:,.0f}" for i in issues)})
            else: accepted.append(path)
        paths=accepted
    if not paths:
        empty=pd.DataFrame(); empty.attrs['rejected_routes']=rejected
        return empty,{}
    rows=[feature_row(g,p,amount,timestamp,message_issue,scenario) for p in paths]
    predictions=predict(bundle,rows)
    predictions.insert(0,'route',[' > '.join(p) for p in paths]); predictions['hops']=[r['hops'] for r in rows]
    predictions['objective_score']=sum(w[i]*predictions[c]/scale for i,(c,scale) in enumerate(SCALES.items()))
    # Pareto dominance over three predicted objectives (not a proof of real feasibility).
    vals=predictions[list(SCALES)].to_numpy()
    predictions['pareto_efficient']=[not np.any(np.all(vals<=v,axis=1)&np.any(vals<v,axis=1)) for v in vals]
    predictions=predictions.sort_values(['objective_score','hops','route']).reset_index(drop=True)
    predictions.attrs['rejected_routes']=rejected
    return predictions,dict(zip([' > '.join(p) for p in paths],rows))


LABELS={'predicted_minutes':('slower','min'),'predicted_fee_myr':('more expensive','RM'),'delay_probability':('riskier','pts')}

def explain_alternatives(ranked):
    """Plain-language reason each non-recommended route ranked lower (differences in predicted outcomes)."""
    if ranked.empty: return pd.DataFrame()
    best=ranked.iloc[0]; out=[]
    for i,r in ranked.iloc[1:].iterrows():
        worse,better=[],[]
        for c,(word,unit) in LABELS.items():
            diff=r[c]-best[c]
            scale=100 if c=='delay_probability' else 1
            txt=f"{abs(diff)*scale:.1f} {unit}" if unit!='RM' else f"RM {abs(diff):.2f}"
            if diff>1e-9: worse.append(f"{word} by {txt}")
            elif diff<-1e-9: better.append(f"{word.replace('slower','faster').replace('more expensive','cheaper').replace('riskier','safer')} by {txt}")
        reason=('; '.join(worse) or 'equal on predicted outcomes')+('. Better on: '+', '.join(better) if better else '')
        out.append({'rank':i+1,'route':r.route,'score_gap':r.objective_score-best.objective_score,'pareto_efficient':bool(r.pareto_efficient),
                    'why_not_chosen':reason[0].upper()+reason[1:]})
    return pd.DataFrame(out)

def backup_route(ranked):
    """Best-ranked route sharing no intermediary institution with the recommended one (node-disjoint backup)."""
    if len(ranked)<2: return None
    used=set(ranked.iloc[0].route.split(' > ')[1:-1])
    for _,r in ranked.iloc[1:].iterrows():
        if not used & set(r.route.split(' > ')[1:-1]): return r
    return None

def message_delay_impact(g,bundle,source,dest,amount,timestamp,issue):
    """Predicted duration on the fastest-predicted eligible path with a clean vs defective message (same path)."""
    from .network import eligible_routes
    paths=[p for p in eligible_routes(g,source,dest) if not liquidity_issues(g,p,amount)]
    if not paths: return None
    clean=predict(bundle,[feature_row(g,p,amount,timestamp,'none') for p in paths])
    i=int(clean.predicted_minutes.idxmin()); p=paths[i]
    bad=predict(bundle,[feature_row(g,p,amount,timestamp,issue)]) if issue!='none' else clean.iloc[[i]]
    return {'source':source,'destination':dest,'route':' > '.join(p),'issue':issue,
            'base_minutes':float(clean.predicted_minutes.iloc[i]),'issue_minutes':float(bad.predicted_minutes.iloc[0])}
