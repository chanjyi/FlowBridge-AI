"""Generate independent synthetic data; no competition or customer data is used."""
import numpy as np
import pandas as pd
from .network import COUNTRIES, Scenario, build_network, eligible_routes, route_attributes
from .settlement import path_amount_limit

FEATURES = ['source','destination','send_currency','receive_currency','amount_myr','hour_utc',
            'weekday','message_issue','hops','base_minutes','base_fee_myr','route_reliability','min_capacity','load']
CATEGORICAL = ['source','destination','send_currency','receive_currency','message_issue']
NUMERIC = [c for c in FEATURES if c not in CATEGORICAL]
DELAY_THRESHOLD_MINUTES = 180
# Ranges used by the generator for scenario-type inputs (see generate_transactions).
GENERATOR_RANGES = {'load': (0.55, 2.5), 'fee_multiplier': (0.85, 1.25)}

def scenario_outside_training(scenario):
    """Scenario settings never produced by the generator; predictions there are extrapolations."""
    out=[]
    if not GENERATOR_RANGES['fee_multiplier'][0]<=scenario.fee_multiplier<=GENERATOR_RANGES['fee_multiplier'][1]:
        out.append(f"Fee multiplier {scenario.fee_multiplier:.2f} is outside the simulated range "
                   f"{GENERATOR_RANGES['fee_multiplier'][0]}–{GENERATOR_RANGES['fee_multiplier'][1]}")
    if not GENERATOR_RANGES['load'][0]<=scenario.load<=GENERATOR_RANGES['load'][1]:
        out.append(f"Load {scenario.load:.2f} is outside the simulated range "
                   f"{GENERATOR_RANGES['load'][0]}–{GENERATOR_RANGES['load'][1]}")
    return out

def feature_row(g, path, amount, timestamp, message_issue='none', scenario=Scenario()):
    ts=pd.Timestamp(timestamp)
    if pd.isna(ts): raise ValueError('Initiation timestamp is required')
    if len(path) < 2 or len(path) != len(set(path)) or len(path) > 4:
        raise ValueError('Route must be simple and contain one to three edges')
    if any(node not in g for node in path) or any(not g.has_edge(a,b) for a,b in zip(path,path[1:])):
        raise ValueError('Route must follow existing directed edges')
    if any(g.nodes[node].get('role') != 'Correspondent' for node in path[1:-1]):
        raise ValueError('Only correspondent institutions may relay a payment')
    if scenario.outage in path: raise ValueError('Route contains an unavailable institution')
    if ts.tzinfo is None: ts=ts.tz_localize('UTC')
    else: ts=ts.tz_convert('UTC')
    if not np.isfinite(amount) or amount <= 0: raise ValueError('Amount must be positive and finite')
    if message_issue not in ('none','format','missing_reference'): raise ValueError('Unknown message issue')
    source,dest=g.nodes[path[0]]['country'],g.nodes[path[-1]]['country']
    return {'source':source,'destination':dest,'send_currency':COUNTRIES[source][1],
            'receive_currency':COUNTRIES[dest][1],'amount_myr':float(amount),'hour_utc':ts.hour,
            'weekday':ts.weekday(),'message_issue':message_issue,**route_attributes(g,path,scenario)}

def generate_transactions(n=12000, seed=42):
    if n<100: raise ValueError('Generate at least 100 records')
    rng=np.random.default_rng(seed); g=build_network(); codes=list(COUNTRIES)
    paths={(a,b):eligible_routes(g,a,b) for a in codes for b in codes if a!=b}
    limits={tuple(p):path_amount_limit(g,p) for options in paths.values() for p in options}
    start=pd.Timestamp('2025-01-01',tz='UTC')
    # Fixed simulated 180-day period; chronological ordering avoids random split leakage.
    offsets=np.sort(rng.integers(0,180*24*60,size=n)); records=[]
    for i,offset in enumerate(offsets):
        a,b=rng.choice(codes,2,replace=False); options=paths[a,b]
        pick=int(rng.integers(len(options))); path=options[pick]
        timestamp=start+np.timedelta64(int(offset),'m'); amount=float(np.clip(rng.lognormal(8.2,1.3),100,250000))
        # Respect the same fictional liquidity limits as the route optimizer. No extra random draws, so rows
        # whose sampled route already carries the amount are unchanged.
        if amount>limits[tuple(path)]:
            feasible=[p for p in options if limits[tuple(p)]>=amount]
            if not feasible:  # above every route's limit: cap at the corridor's largest carrying amount
                amount=max(limits[tuple(p)] for p in options); feasible=[p for p in options if limits[tuple(p)]>=amount]
            path=feasible[pick%len(feasible)]
        issue=str(rng.choice(['none','format','missing_reference'],p=[.94,.035,.025]))
        load=float(np.clip(rng.lognormal(0,.24),.55,2.5)); fee_factor=float(rng.uniform(.85,1.25))
        f=feature_row(g,path,amount,timestamp,issue,Scenario(load=load,fee_multiplier=fee_factor))
        weekend=timestamp.weekday()>=5; afterhours=not 7<=timestamp.hour<17
        # Unknown stochastic outcomes added after features; these relationships are invented.
        congestion=max(0,load*170/f['min_capacity']-.7)
        duration=(f['base_minutes']*(.72+.42*load)+38*congestion+23*weekend+18*afterhours+
                  55*(issue!='none')+18*(amount>50000)+rng.normal(0,21)+
                  (rng.gamma(2,28) if rng.random()<.075 else 0))
        fee=max(0.1,f['base_fee_myr']+amount*.00018+rng.normal(0,2.0))
        duration=round(max(3,duration),2)
        records.append({'transaction_id':f'SIM-{i:07d}','timestamp_utc':timestamp,'route':' > '.join(path),
                        **f,'duration_minutes':duration,'fee_myr':round(fee,2),
                        'delayed':int(duration>DELAY_THRESHOLD_MINUTES),'data_origin':'synthetic'})
    return pd.DataFrame(records)
