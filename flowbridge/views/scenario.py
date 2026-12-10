"""Scenario lab page: baseline vs stress what-if with extrapolation warnings."""
import streamlit as st
from .workflow import bind_stress
from ..network import Scenario, HUBS, hub
from ..data import scenario_outside_training
from ..model import ood_assessment
from ..optimizer import rank_routes
from .. import charts
from ..ui_theme import C, route_chain
from .common import plot, html, page_header, footer, payment_controls, weights_controls, path_steps, route_table, label, no_route_help


def render(ctx):
    bundle, g = ctx.bundle, ctx.g
    page_header('Scenario lab', 'Stress-test route availability and predicted outcomes against a baseline.')
    with st.container(border=True):
        label('Payment request')
        source, dest, amount, ts, issue = payment_controls('scenario')
        weights = weights_controls('scenario')
        label('Stress conditions', C['amber'])
        a, b, c = st.columns(3)
        outage = a.selectbox('Unavailable correspondent hub', ['None'] + [hub(x) for x in HUBS], **bind_stress('outage','scenario_outage'))
        load = b.slider('Traffic load multiplier', .5, 2.5, step=.1, **bind_stress('load','scenario_load'))
        fee_factor = c.slider('Base fee multiplier', .5, 2., step=.1, **bind_stress('fee_multiplier','scenario_fee_factor'))
    scenario = Scenario(load=load, outage=None if outage == 'None' else outage, fee_multiplier=fee_factor)
    st.session_state['_stress']=dict(load=load,outage=scenario.outage,fee_multiplier=fee_factor)
    if sum(weights)==0:
        st.error('Set at least one route priority above zero.'); return
    base, _ = rank_routes(g, bundle, source, dest, amount, ts, weights, message_issue=issue)
    stress, sfeat = rank_routes(g, bundle, source, dest, amount, ts, weights, scenario, issue)
    warn = scenario_outside_training(scenario)
    if not stress.empty:
        o = ood_assessment(bundle, sfeat[stress.iloc[0].route])
        warn += [f"{f['feature']}={f['value']:.2f} outside training p1–p99 ({f['train_p01']:.2f}–{f['train_p99']:.2f})" for f in o['marginal']]
        if o['multivariate_flag']: warn.append(f"unusual input combination (isolation-forest percentile {o['multivariate_percentile']:.1%})")
    if warn: st.warning('Extrapolation warning — tree models do not extrapolate reliably:\n\n- ' + '\n- '.join(dict.fromkeys(warn)))
    l, r = st.columns(2)
    for col, title, data, good in [(l, 'Baseline', base, True), (r, 'Stress scenario', stress, False)]:
        with col:
            if data.empty:
                html(f'<div class="fb-card"><div class="fb-kpi-label">{title}</div><div class="fb-kpi-value" style="color:{C["red"]}">No eligible route</div></div>')
                continue
            top = data.iloc[0]
            html(route_chain(path_steps(g, top.route.split(' > ')), good=good, title=f'{title} · {len(data)} eligible paths',
                             chips=(f'{top.predicted_minutes:.0f} min ({top.minutes_p10:.0f}–{top.minutes_p90:.0f})',
                                    f'RM {top.predicted_fee_myr:.2f}', f'{top.delay_probability:.0%} delay risk')))
    if base.empty:
        no_route_help(g, source, dest, amount, key='scenario_use_cap')
    elif stress.empty:
        no_route_help(g, source, dest, amount, scenario, key='scenario_stress_use_cap')
    if not base.empty and not stress.empty:
        b0, s0 = base.iloc[0], stress.iloc[0]
        k = st.columns(4)
        k[0].metric('Stress ETA', f'{s0.predicted_minutes:.0f} min', f'{s0.predicted_minutes-b0.predicted_minutes:+.0f} min', delta_color='inverse')
        k[1].metric('Stress fee', f'RM {s0.predicted_fee_myr:.2f}', f'{s0.predicted_fee_myr-b0.predicted_fee_myr:+.2f}', delta_color='inverse')
        k[2].metric('Stress delay risk', f'{s0.delay_probability:.1%}', f'{(s0.delay_probability-b0.delay_probability)*100:+.1f} pts', delta_color='inverse')
        k[3].metric('Eligible paths', len(stress), f'{len(stress)-len(base):+d} vs baseline', delta_color='normal' if len(stress) != len(base) else 'off')
    if not stress.empty:
        plot(charts.route_map(g, stress.iloc[0].route.split(' > '), outage=scenario.outage,
                              alt_path=base.iloc[0].route.split(' > ') if not base.empty and base.iloc[0].route != stress.iloc[0].route else None,
                              alt_name='Baseline recommendation'), key='stress_map')
        st.caption('Green: recommended route under stress. Dashed amber: baseline recommendation when it differs. ✕ marks the unavailable hub.')
        with st.expander('All stress-scenario candidate routes'):
            route_table(stress, 'stress_routes')
    st.caption('Deterministic what-if on ML predictions. For stochastic delays, operating windows and cascading failures use the Resilience lab.')
    footer()
