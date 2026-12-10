"""Resilience lab page (Phase 3): Monte Carlo, cascading disruption, bottlenecks, settlement constraints."""
import pandas as pd
import streamlit as st
from ..network import HUBS, hub, Scenario
from .workflow import preferences
from ..optimizer import rank_routes, backup_route
from ..resilience import simulate_route, summarise_simulation, MCAssumptions, corridor_demand, cascade, bottlenecks
from ..settlement import window_table, LIQUIDITY_LIMIT_MYR, DIRECT_LINK_LIMIT_MYR, liquidity_issues
from .. import charts
from ..ui_theme import kpi_card, section
from .common import plot, html, page_header, footer, payment_controls, label, no_route_help


@st.cache_data(show_spinner='Simulating payments…')
def _simulate(paths, amount, ts, runs, load, issue, windows, seed):
    from ..network import build_network
    g = build_network()
    return {p: simulate_route(g, p.split(' > '), amount, ts, runs, load, issue, seed, MCAssumptions(respect_windows=windows))
            for p in paths}


def render(ctx):
    df, bundle, g, seed = ctx.df, ctx.bundle, ctx.g, ctx.seed
    page_header('Resilience lab', 'Monte Carlo delays, settlement windows, cascading hub failures and bottlenecks on the fictional network.')
    st.info('Mechanistic simulator with explicit, illustrative assumptions (operating windows, M/M/1 queues, link exceptions, liquidity holds). '
            'It is separate from the ML models and does not describe any real payment system.', icon='🧪')
    t1, t2, t3, t4 = st.tabs(['Monte Carlo delays', 'Cascading disruption', 'Bottlenecks', 'Settlement constraints'])
    with t1:
        with st.container(border=True):
            label('Payment to simulate')
            source, dest, amount, ts, issue = payment_controls('mc', default_hour=2)
            a, b, c, d = st.columns(4)
            runs = a.select_slider('Simulated payments per route', [1000, 2000, 5000, 10000], 2000)
            load = b.slider('Network load', .5, 2.5, st.session_state.get('_stress',{}).get('load',1.0), .1, key='mc_load')
            deadline_h = c.slider('Deadline (hours)', 1, 72, 24)
            windows = d.toggle('Apply operating windows', True)
            include_held = st.toggle('Include routes over fictional liquidity limits (simulated liquidity hold)', False, key='mc_include_held',
                                     help='Route optimizer excludes these routes. Here they are kept so the simulator can show the cost of a '
                                          'liquidity hold. Their ranking still comes from the ML models, which do not model holds.')
        pref=preferences()
        if sum(pref.values())==0:
            st.error('Set at least one route priority above zero in Route optimizer.'); return
        outage=st.selectbox('Unavailable hub for this payment',['None']+[hub(x) for x in HUBS],
                            index=(['None']+[hub(x) for x in HUBS]).index(st.session_state.get('_stress',{}).get('outage') or 'None'))
        ranked, _ = rank_routes(g, bundle, source, dest, amount, ts, tuple(pref[k] for k in ('speed','fee','risk')),
                               scenario=Scenario(load=load,outage=None if outage=='None' else outage),message_issue=issue,
                               require_liquidity=not include_held)
        if ranked.empty:
            no_route_help(g, source, dest, amount, Scenario(load=load,outage=None if outage=='None' else outage),
                          key='mc_use_cap', hold_option=True)
        else:
            paths = list(ranked.route.head(3))
            backup = backup_route(ranked)
            if backup is not None and backup.route not in paths: paths.append(backup.route)
            paths = tuple(paths)
            st.caption('Includes the recommended route, the next two candidates and an intermediary-disjoint backup when available.')
            sims = _simulate(paths, amount, ts, runs, load, issue, windows, seed)
            summ = {p.replace(' > ', '→'): summarise_simulation(s, deadline_h * 60) for p, s in sims.items()}
            best = list(summ)[0]; s0 = summ[best]
            k = st.columns(4)
            k[0].markdown(kpi_card('Median arrival (top route)', f"{s0['p50']/60:.1f} h", f"P90 {s0['p90']/60:.1f} h · P99 {s0['p99']/60:.1f} h"), unsafe_allow_html=True)
            k[1].markdown(kpi_card(f'On time within {deadline_h} h', f"{s0['on_time_probability']:.0%}", f'{runs:,} simulated payments',
                                   tone='up' if s0['on_time_probability'] >= .9 else 'down'), unsafe_allow_html=True)
            k[2].markdown(kpi_card('Exception rate', f"{s0['exception_rate']:.1%}", 'link failures needing investigation'), unsafe_allow_html=True)
            liq = liquidity_issues(g, paths[0].split(' > '), amount)
            held = [p for p in paths if liquidity_issues(g, p.split(' > '), amount)]
            k[3].markdown(kpi_card('Liquidity hold (top route)', 'Yes' if liq else 'None',
                                   (', '.join(i['where'] for i in liq) if liq else 'amount within fictional limits')
                                   + (f' · {len(held)} of {len(paths)} simulated routes held' if held else ''),
                                   tone='down' if liq else 'up'), unsafe_allow_html=True)
            if held:
                st.caption('Held routes exceed a fictional liquidity limit; the simulator adds a uniform '
                           f'{MCAssumptions().liquidity_hold[0]:.0f}–{MCAssumptions().liquidity_hold[1]:.0f} min hold on the limited hop.')
            html(section('Probability of arrival over time', 'ranked routes and available backup · same random seed'))
            plot(charts.ecdf_chart({k_: v.total_minutes for k_, v in zip(summ, sims.values())}, deadline_h * 60), key='ecdf')
            l, r = st.columns([1.2, 1])
            with l:
                plot(charts.components_chart(summ), key='components')
            with r:
                tab = pd.DataFrame([{'route': k_, 'P50 (h)': v['p50'] / 60, 'P90 (h)': v['p90'] / 60, 'P99 (h)': v['p99'] / 60,
                                     'on time': v['on_time_probability'], 'exceptions': v['exception_rate']} for k_, v in summ.items()])
                st.dataframe(tab, hide_index=True, width='stretch', column_config={
                    'P50 (h)': st.column_config.NumberColumn(format='%.1f'), 'P90 (h)': st.column_config.NumberColumn(format='%.1f'),
                    'P99 (h)': st.column_config.NumberColumn(format='%.1f'),
                    'on time': st.column_config.ProgressColumn(min_value=0., max_value=1., format='percent'),
                    'exceptions': st.column_config.NumberColumn(format='percent')})
            with st.expander('Simulation assumptions'):
                a_ = MCAssumptions()
                st.markdown(f'''- Processing per link: lognormal around the link's fictional base minutes (σ = {a_.processing_sigma}).
- Queueing: zero wait with probability 1−ρ; otherwise exponential with mean service/(1−ρ), where ρ = {a_.utilisation_at_load_1} × load × 130 / capacity (capped at {a_.max_rho}).
- Link exception with probability 1 − link reliability; investigation time gamma(2, {a_.exception_mean_minutes/2:.0f}) min.
- Defective message: exponential repair time, mean {a_.message_repair_minutes:.0f} min. Liquidity hold: uniform {a_.liquidity_hold[0]:.0f}–{a_.liquidity_hold[1]:.0f} min when the amount exceeds a fictional limit.
- Operating windows: fictional Mon–Fri local windows (banks 08–18, hubs 06–22), standard UTC offsets, no DST or holidays.''')
    with t2:
        dem = corridor_demand(df)
        a, b = st.columns([1.2, 1])
        init = a.multiselect('Initial hub failure(s)', [hub(x) for x in HUBS], default=['SG-H'])
        alpha = b.slider('Spare capacity α (capacity = (1+α) × baseline load)', 0.0, 3.0, 1.0, 0.1)
        if not init:
            st.info('Select at least one hub to fail.')
        else:
            res = cascade(g, dem, init, alpha)
            k = st.columns(4)
            k[0].markdown(kpi_card('Hubs failed (final)', f"{len(res['final_failed'])} / {len(HUBS)}", ', '.join(res['final_failed'])), unsafe_allow_html=True)
            k[1].markdown(kpi_card('Cascade rounds', f"{len(res['rounds']) - 1}", 'overload propagation steps'), unsafe_allow_html=True)
            k[2].markdown(kpi_card('Demand unserved', f"{res['final_unserved_share']:.0%}", 'corridors with no eligible route',
                                   tone='down' if res['final_unserved_share'] > 0 else 'up'), unsafe_allow_html=True)
            k[3].markdown(kpi_card('Disconnected corridors', f"{res['rounds'][-1]['disconnected_corridors']}", 'of 132 directed corridors'), unsafe_allow_html=True)
            l, r = st.columns(2)
            with l: plot(charts.cascade_chart(res), key='cascade')
            with r: plot(charts.stress_map(g, bottlenecks(g, dem, res['final_failed']), res['final_failed'], height=330), key='cascade_map')
            st.caption('Motter–Lai style overload model: after each failure, demand is re-assigned to the fastest remaining eligible route; '
                       'hubs pushed above their capacity fail next round. Endpoints never fail. Demand = average synthetic transfers per corridor per day. '
                       'Lightly used hubs get small capacities, so they can be the first to tip over when traffic is re-routed onto them.')
    with t3:
        dem = corridor_demand(df)
        failed = st.multiselect('Hubs unavailable', [hub(x) for x in HUBS], key='bn_failed')
        bott = bottlenecks(g, dem, failed)
        if bott.empty:
            st.error('No traffic can be routed.')
        else:
            plot(charts.stress_map(g, bott, failed), key='stress_map')
            show = bott.head(12)
            st.dataframe(show[['link', 'flow_share', 'capacity_index', 'stress_index']], hide_index=True, width='stretch', column_config={
                'flow_share': st.column_config.NumberColumn('Share of all demand', format='percent'),
                'capacity_index': st.column_config.NumberColumn('Fictional capacity index'),
                'stress_index': st.column_config.ProgressColumn('Relative stress (max = 100)', min_value=0, max_value=100, format='%.0f')})
            st.caption(f"Relative ranking only: flow ÷ fictional capacity, rescaled so the busiest link = 100. "
                       f"Unserved demand: {bott.attrs.get('unserved_share', 0):.0%}.")
    with t4:
        wt = window_table(g)
        l, r = st.columns([1.3, 1])
        with l:
            html(section('Operating windows on a weekday (UTC)', 'green = open'))
            plot(charts.window_heatmap(wt), key='windows')
        with r:
            html(section('Fictional liquidity limits', 'largest single payment relayed without a hold'))
            lim = pd.DataFrame([{'institution': k_, 'limit (MYR eq.)': v} for k_, v in LIQUIDITY_LIMIT_MYR.items()] +
                               [{'institution': 'Any direct bilateral link', 'limit (MYR eq.)': DIRECT_LINK_LIMIT_MYR}])
            st.dataframe(lim, hide_index=True, width='stretch', column_config={'limit (MYR eq.)': st.column_config.NumberColumn(format='%d')})
            st.dataframe(wt[['institution', 'local_window', 'utc_window']], hide_index=True, width='stretch', height=300)
        st.caption('All windows and limits are invented for the simulation. Real cut-offs depend on each institution, currency and payment system.')
    footer()
