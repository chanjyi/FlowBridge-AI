"""Persistent payment case shared across pages; widget keys are deliberately temporary."""
from datetime import date, datetime, time
import pandas as pd
import streamlit as st
from ..network import Scenario
from ..optimizer import rank_routes, backup_route

DEFAULT_PAYMENT=dict(source='MY',dest='DE',amount=10000.0,date=date(2025,3,4),hour=10,minute=0,issue='none',transaction=None)
DEFAULT_PREFERENCES=dict(speed=50,fee=30,risk=20)
DEFAULT_STRESS=dict(load=1.5,outage=None,fee_multiplier=1.0)
ISSUE_LABELS={'none':'clean message','format':'format issue','missing_reference':'missing reference'}


def sync_stress(field,key):
    data=st.session_state.get('_stress',DEFAULT_STRESS).copy()
    value=st.session_state[key]
    data[field]=None if field=='outage' and value=='None' else value
    st.session_state['_stress']=data


def bind_stress(field,key):
    value=st.session_state.get('_stress',DEFAULT_STRESS)[field]
    st.session_state[key]='None' if field=='outage' and value is None else value
    return dict(key=key,on_change=sync_stress,args=(field,key))

def payment():
    if '_payment' not in st.session_state: st.session_state['_payment']=DEFAULT_PAYMENT.copy()
    return {**DEFAULT_PAYMENT,**st.session_state['_payment']}

def preferences():
    return st.session_state.get('_preferences',DEFAULT_PREFERENCES).copy()

def sync_field(group,field,key):
    data=payment() if group=='_payment' else preferences()
    data[field]=st.session_state[key]
    if group=='_payment':
        data['transaction']=None
        if data['source']==data['dest']: data['dest']='DE' if data['source']!='DE' else 'MY'
    st.session_state[group]=data

def bind(group,field,key):
    data=payment() if group=='_payment' else preferences()
    st.session_state[key]=data[field]
    return dict(key=key,on_change=sync_field,args=(group,field,key))

def timestamp(p=None):
    p=p or payment()
    return pd.Timestamp(datetime.combine(p['date'],time(hour=int(p['hour']),minute=int(p.get('minute',0)))),tz='UTC')

def use_transaction(row,page='🕸️  Network intelligence'):
    ts=pd.Timestamp(row['timestamp_utc'])
    st.session_state['_payment']=dict(source=row['source'],dest=row['destination'],amount=float(row['amount_myr']),
        date=ts.date(),hour=ts.hour,minute=ts.minute,issue=row['message_issue'],transaction=row['transaction_id'])
    st.session_state['_workspace']=page

def navigate(page): st.session_state['_workspace']=page

def set_amount(amount):
    """Callback: set the shared case amount (used by the 'use largest supported amount' buttons)."""
    data=payment(); data['amount']=float(max(100.0,min(250000.0,amount))); data['transaction']=None
    st.session_state['_payment']=data

def banner():
    p=payment()
    st.caption(f"Current payment case: {p['source']} → {p['dest']} · RM {p['amount']:,.2f} equivalent · "
               f"{timestamp(p):%Y-%m-%d %H:%M} UTC · {ISSUE_LABELS.get(p['issue'],p['issue'])}"+(f" · {p['transaction']}" if p['transaction'] else ''))
    with st.expander('Continue this investigation'):
        st.caption('Payment details and priorities carry across Route optimizer, Scenario lab and Resilience lab. '
                   'Network and model statistics use the full selected synthetic dataset; Research retains its separately labelled what-if inputs.')
        pages=['🕸️  Network intelligence','🧭  Route optimizer','⚡  Scenario lab','🛡️  Resilience lab','📈  Executive summary']
        for col,page in zip(st.columns(len(pages)),pages):
            col.button(page,key='go_'+page,on_click=navigate,args=(page,))

def case_brief(ctx):
    p=payment(); pref=preferences(); weights=tuple(pref[k] for k in ('speed','fee','risk'))
    if sum(weights)==0: return 'Set at least one route priority above zero.'
    baseline,_=rank_routes(ctx.g,ctx.bundle,p['source'],p['dest'],p['amount'],timestamp(p),weights,message_issue=p['issue'])
    stress=Scenario(**st.session_state.get('_stress',dict(load=1.5,outage=None,fee_multiplier=1.0)))
    stressed,_=rank_routes(ctx.g,ctx.bundle,p['source'],p['dest'],p['amount'],timestamp(p),weights,stress,p['issue'])
    lines=['# Current payment investigation (SIMULATED)',
           f"Dataset: {ctx.n} rows, seed {ctx.seed}. Transaction: {p['transaction'] or 'manual hypothetical case'}.",
           f"{p['source']} → {p['dest']} · RM {p['amount']:,.2f} equivalent · {timestamp(p):%Y-%m-%d %H:%M} UTC · message: {ISSUE_LABELS.get(p['issue'], p['issue'])}.",
           f"Priority weights (speed, fee, risk): {weights}. Liquidity limits enforced; windows are analysed separately."]
    for title,ranked in [('Baseline',baseline),('Stress scenario',stressed)]:
        lines.append(f'## {title}')
        if ranked.empty:
            from ..network import eligible_routes
            from ..settlement import corridor_amount_limit
            cap=corridor_amount_limit(ctx.g,eligible_routes(ctx.g,p['source'],p['dest'],Scenario() if title=='Baseline' else stress))
            lines.append('No eligible route for these constraints.'+(f' The largest amount any available route carries within the fictional '
                         f'liquidity limits is RM {cap:,.0f}.' if 0<cap<p['amount'] else ''))
            continue
        r=ranked.iloc[0]
        lines.append(f"{r.route} · {r.predicted_minutes:.1f} min · RM {r.predicted_fee_myr:.2f} · calibrated delay risk {r.delay_probability:.1%}.")
        backup=backup_route(ranked)
        lines.append('Backup avoiding the recommended intermediaries: '+(backup.route if backup is not None else 'unavailable'))
    lines.extend([f'Stress: unavailable hub {stress.outage or "none"}, load {stress.load}, fee multiplier {stress.fee_multiplier}.',
                  'Synthetic decision-support only. No real payment execution, eligibility verification or banking accuracy validation.'])
    return '\n\n'.join(lines)
