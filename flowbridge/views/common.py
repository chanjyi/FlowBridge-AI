"""Shared Streamlit helpers, caches and controls for the dashboard pages (presentation only)."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from ..network import COUNTRIES, build_network, eligible_routes, route_centrality, outage_impact, HUBS, hub
from ..data import generate_transactions
from ..model import train_models, explain_duration
from ..ui_theme import C

# Map outlines are bundled in ./static (sane-topojson, MIT; Natural Earth data) so geo charts work offline.
PLOT_CFG = {'displayModeBar': False, 'scrollZoom': False, 'topojsonURL': 'app/static/'}
SIM_NOTE = ('Simulation only — not an operational payment service, bank routing recommendation, FX quote or compliance '
            'certification. All transactions, institutions, fees, timings and links are fictional. Do not enter customer data.')
SHORT_NAME = {'United Kingdom': 'UK', 'United States': 'USA'}


@dataclass
class Ctx:
    df: pd.DataFrame
    bundle: object
    g: object
    n: int
    seed: int


# ------------------------------------------------------------------ caches
@st.cache_resource(show_spinner='Generating synthetic transactions and training models…')
def load_demo(n, seed):
    data = generate_transactions(n, seed); return data, train_models(data, seed), build_network()


@st.cache_data(show_spinner=False)
def route_explanation(n, seed, row):
    _, bundle, _ = load_demo(n, seed); return explain_duration(bundle, row)


@st.cache_data(show_spinner=False)
def network_stats():
    g = build_network()
    cent = route_centrality(g)
    impact = pd.DataFrame([outage_impact(g, hub(h)) for h in HUBS])
    diversity = [len(eligible_routes(g, a, b)) for a in COUNTRIES for b in COUNTRIES if a != b]
    return cent, impact, diversity


@st.cache_data(show_spinner='Training XGBoost, LightGBM, gradient boosting and random forest on the same split…')
def cached_comparison(n, seed):
    from ..benchmark import compare_models
    df, _, _ = load_demo(n, seed); c = compare_models(df, seed)
    return c, dict(c.attrs)


@st.cache_data(show_spinner='Running expanding-window validation…')
def cached_rolling(n, seed):
    from ..benchmark import rolling_validation
    df, _, _ = load_demo(n, seed); return rolling_validation(df, seed)


@st.cache_resource(show_spinner='Fitting anomaly detector and scoring the injected test window…')
def cached_anomaly(n, seed, method, flag_rate, suite='extreme'):
    from ..anomaly import evaluate_detector
    df, _, _ = load_demo(n, seed); return evaluate_detector(df, seed, 0.015, flag_rate, method,suite)


@st.cache_data(show_spinner='Comparing anomaly detectors…')
def cached_detector_comparison(n, seed, flag_rate, suite='extreme'):
    from ..anomaly import compare_detectors
    df, _, _ = load_demo(n, seed); return compare_detectors(df, seed, 0.015, flag_rate,suite)


# ------------------------------------------------------------------ rendering helpers
def plot(fig, key=None):
    st.plotly_chart(fig, width='stretch', config=PLOT_CFG, key=key)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def fmt_country(code): return f'{COUNTRIES[code][0]} ({code})'


def fmt_money(v):
    for div, suf in [(1e9, 'B'), (1e6, 'M'), (1e3, 'K')]:
        if abs(v) >= div: return f'RM {v/div:.2f}{suf}'
    return f'RM {v:,.0f}'


def page_header(title, subtitle):
    html(f'''<div class="fb-hero" style="margin-bottom:6px"><div><div class="fb-eyebrow">FlowBridge AI / {title}</div>
      <h1 style="font-size:1.9rem">{title}</h1><p>{subtitle}</p></div>
      <div><span class="fb-pill"><span class="fb-dot"></span>SIMULATED DATA · NOT A PAYMENT SERVICE</span></div></div>''')


def footer():
    html(f'<div class="fb-footer">⚠️ {SIM_NOTE} Model outputs are associations learned from a synthetic generator and say nothing about real-world accuracy.</div>')


def label(text, color=None):
    html(f'<div class="fb-kpi-label" style="margin:4px 0 6px{";color:" + color if color else ""}">{text}</div>')


# ------------------------------------------------------------------ controls
def payment_controls(prefix, default_hour=10):
    from .workflow import bind, timestamp
    a, b, c = st.columns(3)
    source = a.selectbox('Sending market', list(COUNTRIES), format_func=fmt_country, **bind('_payment','source',prefix+'source'))
    dests = [k for k in COUNTRIES if k != source]
    dest = b.selectbox('Receiving market', dests, format_func=fmt_country, **bind('_payment','dest',prefix+'dest'))
    amount = c.number_input('Amount (MYR equivalent)', min_value=100., max_value=250000., step=100., **bind('_payment','amount',prefix+'amount'))
    a, b, c, d = st.columns(4)
    a.date_input('Initiation date (UTC)', **bind('_payment','date',prefix+'date'),
                        help='The ML model uses only weekday and hour. The Monte Carlo simulator also applies fictional operating windows.')
    b.slider('Initiation hour (UTC)', 0, 23, **bind('_payment','hour',prefix+'hour'))
    c.number_input('Initiation minute (UTC)',min_value=0,max_value=59,step=1,**bind('_payment','minute',prefix+'minute'))
    issue = d.selectbox('Message condition', ['none', 'format', 'missing_reference'], **bind('_payment','issue',prefix+'issue'),
                        format_func=lambda x: {'none': 'Clean message', 'format': 'Format issue', 'missing_reference': 'Missing reference'}[x])
    ts = timestamp()
    st.caption(f'{COUNTRIES[source][1]} → {COUNTRIES[dest][1]} · amounts and fees in MYR equivalents; no FX conversion is performed.')
    return source, dest, amount, ts, issue


def weights_controls(prefix):
    from .workflow import bind
    a, b, c = st.columns(3)
    weights = (a.slider('⚡ Speed priority', 0, 100, **bind('_preferences','speed',prefix+'speed')),
               b.slider('💰 Fee priority', 0, 100, **bind('_preferences','fee',prefix+'fee')),
               c.slider('🛡️ Low delay-risk priority', 0, 100, **bind('_preferences','risk',prefix+'risk')))
    if sum(weights) == 0:
        st.error('Set at least one priority above zero to rank routes.'); st.stop()
    return weights


def path_steps(g, path):
    out = []
    for i, node in enumerate(path):
        country = COUNTRIES[g.nodes[node]['country']][0]
        if len(path) > 3: country = SHORT_NAME.get(country, country)
        role = 'Sending bank' if i == 0 else 'Receiving bank' if i == len(path) - 1 else 'Correspondent'
        out.append((country, f'{role} · {node}'))
    return out


def route_table(ranked, key):
    show = ranked.copy()
    show.insert(0, 'Rank', np.arange(1, len(show) + 1))
    show['route'] = show.route.str.replace(' > ', ' → ')
    cols = [c for c in ['Rank', 'route', 'predicted_minutes', 'minutes_p10', 'minutes_p90', 'predicted_fee_myr', 'fee_p10', 'fee_p90',
                        'delay_probability', 'delay_probability_raw', 'hops', 'objective_score', 'pareto_efficient'] if c in show]
    st.dataframe(show[cols], hide_index=True, width='stretch', key=key, column_config={
        'route': st.column_config.TextColumn('Fictional path', width='large'),
        'predicted_minutes': st.column_config.NumberColumn('ETA (min)', format='%.0f'),
        'minutes_p10': st.column_config.NumberColumn('ETA P10', format='%.0f'),
        'minutes_p90': st.column_config.NumberColumn('ETA P90', format='%.0f'),
        'predicted_fee_myr': st.column_config.NumberColumn('Fee (RM)', format='%.2f'),
        'fee_p10': st.column_config.NumberColumn('Fee P10', format='%.2f'),
        'fee_p90': st.column_config.NumberColumn('Fee P90', format='%.2f'),
        'delay_probability': st.column_config.ProgressColumn('Delay risk (calibrated)', min_value=0., max_value=1., format='percent'),
        'delay_probability_raw': st.column_config.NumberColumn('Before calibration', format='percent'),
        'hops': st.column_config.NumberColumn('Hops'),
        'objective_score': st.column_config.NumberColumn('Score ↓', format='%.3f'),
        'pareto_efficient': st.column_config.CheckboxColumn('Pareto')})


def explanation_chart(effects):
    plot_df = effects.head(12).sort_values('effect_minutes')
    fig = go.Figure(go.Bar(x=plot_df.effect_minutes, y=plot_df.feature, orientation='h',
                           marker_color=[C['amber'] if v > 0 else C['cyan'] for v in plot_df.effect_minutes],
                           hovertemplate='%{y}: %{x:+.1f} min<extra></extra>'))
    fig.update_layout(height=380, xaxis_title='Effect on predicted minutes (+ slower / − faster)', yaxis_title=None)
    return fig


def ood_warning(bundle, features):
    from ..model import ood_assessment
    o = ood_assessment(bundle, features)
    parts = [f"{f['feature']}={f['value']:.2f} (train {f['train_p01']:.2f}–{f['train_p99']:.2f})" for f in o['marginal']]
    if o['multivariate_flag']:
        parts.append(f"unusual combination of inputs (isolation-forest percentile {o['multivariate_percentile']:.1%} of training rows)")
    if parts:
        st.warning('Extrapolation warning — predictions may be unreliable: ' + '; '.join(parts))
    return o


def no_route_help(g, source, dest, amount, scenario=None, key='no_route', hold_option=False):
    """Explain an empty ranking: amount above every route's fictional liquidity limit, or no available path at all."""
    from ..network import Scenario, eligible_routes
    from ..settlement import corridor_amount_limit
    from .workflow import set_amount
    cap = corridor_amount_limit(g, eligible_routes(g, source, dest, scenario or Scenario()))
    if cap <= 0:
        st.error('No eligible route: the unavailable hub removes every path for this corridor in the fictional graph.')
        return
    if amount > cap:
        st.error(f'No eligible route: RM {amount:,.0f} is above every available route\'s fictional liquidity limit. '
                 f'The largest amount this corridor carries is RM {cap:,.0f}.'
                 + (' Or include routes over the limit to simulate a liquidity hold.' if hold_option else ''))
        st.button(f'Use RM {cap:,.0f} (largest supported amount)', key=key, on_click=set_amount, args=(cap,))
    else:
        st.error('No eligible route in the fictional graph for these constraints.')


# ------------------------------------------------------------------ Phase 5–6 helpers
def live_map(g, df=None, route=None, outage=(), height=500, mode='network', title='', caption=''):
    """Autoplaying canvas animation (falls back to a static frame when the user prefers reduced motion).

    The HTML is generated here from fictional network data only (all labels escaped in live_map_html), never from
    user input. st.iframe replaces the deprecated components.v1.html; the fallback keeps older Streamlit 1.x working.
    """
    from ..live_map import live_map_html
    doc = live_map_html(g, df, route, outage, height, mode, title, caption)
    if hasattr(st, 'iframe'):
        st.iframe(doc, height=height + 4)
    else:  # Streamlit releases before st.iframe existed
        import streamlit.components.v1 as components
        components.html(doc, height=height + 4)


@st.cache_data(show_spinner='Comparing World Bank corridor costs with the simulation…')
def cached_benchmark(n, seed):
    from ..research import benchmark_table
    df, bundle, g = load_demo(n, seed); bt = benchmark_table(g, bundle)
    return bt, dict(bt.attrs)


@st.cache_data(show_spinner=False)
def simulated_kpis(n, seed):
    from ..research import simulated_g20_kpis
    df, _, _ = load_demo(n, seed); return simulated_g20_kpis(df)


@st.cache_data(show_spinner='Building the executive summary…')
def executive_facts(n, seed):
    """All numbers used on the Executive summary page, computed once per dataset."""
    from ..network import route_centrality, HUBS, hub
    from ..resilience import corridor_demand, cascade, simulate_route, summarise_simulation
    from ..research import rpw_target_summary, compare_nexus, simulated_g20_kpis
    from ..optimizer import message_delay_impact
    df, bundle, g = load_demo(n, seed); m = bundle.metrics
    cent = route_centrality(g); hubs = {k: v for k, v in cent.items() if g.nodes[k]['role'] == 'Correspondent'}
    top_hub = max(hubs, key=hubs.get)
    # Every single-hub failure is simulated; the summary reports the most damaging one (not a fixed hub).
    dem = corridor_demand(df)
    cascades = {hub(h): cascade(g, dem, [hub(h)], 1.0) for h in HUBS}
    worst = max(cascades, key=lambda h: (cascades[h]['final_unserved_share'], h)); cas = cascades[worst]
    fri = summarise_simulation(simulate_route(g, ['MY-E', 'SG-H', 'DE-E'], 10000, '2025-03-07T16:00Z', 2000, 1.0, 'none', seed), 24 * 60)
    tue = summarise_simulation(simulate_route(g, ['MY-E', 'SG-H', 'DE-E'], 10000, '2025-03-04T02:00Z', 2000, 1.0, 'none', seed), 24 * 60)
    nx = compare_nexus(g, 'MY', 'IN', 2000, '2025-03-07T16:00Z', n=2000, seed=seed)
    msg = message_delay_impact(g, bundle, 'MY', 'DE', 10000, '2025-03-04T09:30Z', 'missing_reference')
    sim = simulated_g20_kpis(df); rpw = rpw_target_summary()
    from ..research import g20_target_points
    speed = next(r for r in g20_target_points() if r['label'].endswith('within 1 hour'))
    return {'rows': len(df), 'sim': sim, 'rpw': rpw, 'top_hub': top_hub, 'top_hub_share': hubs[top_hub],
            'cascade_hub': worst, 'cascade_failed': cas['final_failed'], 'cascade_unserved': cas['final_unserved_share'],
            'cascade_unserved_by_hub': {h: c['final_unserved_share'] for h, c in cascades.items()},
            'g20_1h_target': speed['target'], 'g20_1h_kpi': speed['real'], 'g20_kpi_year': int(speed['kpi_year']),
            'cascade_disconnected': cas['rounds'][-1]['disconnected_corridors'],
            'fri_p50_h': fri['p50'] / 60, 'tue_p50_h': tue['p50'] / 60, 'fri_window_h': fri['mean_components']['window_wait'] / 60,
            'nexus_corr_p50_h': nx['correspondent']['p50'] / 60, 'nexus_p50_min': nx['nexus']['p50'] if nx['nexus'] else None,
            'msg_extra_min': msg['issue_minutes'] - msg['base_minutes'],
            'duration_mae': m['duration']['mae'], 'duration_base_mae': m['duration']['baseline_mae'],
            'pr_auc': m['delay']['pr_auc'], 'ece_raw': m['delay']['calibration']['scores']['raw_fit_window']['ece'],
            'ece_cal': m['delay']['calibration']['scores']['platt']['ece'], 'coverage': m['intervals']['duration']['cqr_coverage'],
            'ood_rate': m['ood']['test_flag_rate']}
