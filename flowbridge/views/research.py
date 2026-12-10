"""Research & benchmarks page (Phase 5): World Bank corridor costs, G20 targets, ASEAN infrastructure, Nexus what-if."""
import streamlit as st
from .. import research as R
from .. import charts
from ..ui_theme import C, kpi_card, section
from .common import plot, html, page_header, footer, fmt_country, label, live_map, cached_benchmark, simulated_kpis


def render(ctx):
    page_header('Research & benchmarks', 'Real, openly licensed aggregate benchmarks next to the simulation — World Bank corridor costs, '
                'G20 targets, ASEAN payment infrastructure and a conceptual Project Nexus what-if.')
    st.info('This page mixes **real published aggregates** (clearly sourced) with **synthetic simulation results**. They are compared, '
            'never merged, and the real data are not used to train any model.', icon='📚')
    t1, t2, t3, t4 = st.tabs(['Corridor costs (World Bank)', 'G20 targets', 'ASEAN & Project Nexus', 'Nexus what-if'])
    with t1:
        s = R.rpw_target_summary()
        k = st.columns(4)
        k[0].markdown(kpi_card('Corridors benchmarked', f"{s['corridors']}", 'between FlowBridge markets · Q3 2025'), unsafe_allow_html=True)
        k[1].markdown(kpi_card('Average cost (USD 200)', f"{s['mean_pct']:.2f}%", f"median {s['median_pct']:.2f}% · range {s['min_pct']:.2f}–{s['max_pct']:.2f}%"), unsafe_allow_html=True)
        k[2].markdown(kpi_card('Above 3% (G20 remittance average target)', f"{s['share_above_3pct']:.0%}", 'of corridors', tone='down'), unsafe_allow_html=True)
        k[3].markdown(kpi_card('Above 5% (no-corridor ceiling)', f"{s['share_above_5pct']:.0%}", f"most expensive: {s['most_expensive']}", tone='down'), unsafe_allow_html=True)
        bt, attrs = cached_benchmark(ctx.n, ctx.seed)
        plot(charts.benchmark_chart(bt), key='bench')
        st.caption(f"Real: average total cost (fee + FX margin) across surveyed providers for sending USD 200, Q3 2025. "
                   f"Simulated: FlowBridge's predicted fee on the cheapest fictional route for RM {attrs['amount_myr']:,.0f} "
                   f"(USD {attrs['usd_amount']} at a fixed illustrative {attrs['myr_per_usd']} MYR/USD), which includes **no FX margin** — "
                   'so the simulation is structurally cheaper. Remittance services and bank correspondent payments are different products. '
                   f'Source of the real figures and the four cards above: {R.RPW_ATTRIBUTION} (CC BY 4.0).')
        with st.expander('Data table and attribution'):
            show = R.load_rpw()[['corridor', 'data_collected', 'amount_usd200_local', 'avg_total_cost_pct_usd200', 'amount_usd500_local', 'avg_total_cost_pct_usd500', 'source_url']]
            st.dataframe(show, hide_index=True, width='stretch', column_config={'source_url': st.column_config.LinkColumn('Source page')})
            st.markdown(f'**Attribution:** {R.RPW_ATTRIBUTION}. Licence: CC BY 4.0. The World Bank does not endorse this project. '
                        'Collected from public corridor pages on 9 Dec 2026 — see `data/benchmarks/SOURCES.md`.')
    with t2:
        t = R.load_targets()
        sim = simulated_kpis(ctx.n, ctx.seed)
        rows = [dict(r, simulated=sim['within_1h'] * 100 if r['label'].endswith('within 1 hour') else None) for r in R.g20_target_points(t)]
        plot(charts.target_bullets(rows), key='bullets')
        st.caption('Real KPIs: FSB 2026 KPIs as reported by FXC Intelligence (retail), World Bank RPW global average (remittances). '
                   'The one-hour simulation marker is descriptive only: synthetic transaction share and surveyed service statistics have different denominators. '
                   'Other simulated markers are omitted because 24 elapsed hours is not a business day, fees omit FX, and displaying predictions does not measure G20 transparency.')
        st.caption(f"Separate synthetic diagnostics: {sim['within_1_business_day']:.1%} within 24 elapsed hours; "
                   f"mean fee/amount {sim['mean_fee_pct_small']:.2f}% for payments ≤ RM 2,250 (no FX). These do not establish target attainment.")
        st.dataframe(t, hide_index=True, width='stretch')
    with t3:
        html(section('Project Nexus — published implementation plan', '2027 go-live target; no live operation verified here'))
        html(charts.nexus_timeline_html([
            ('2022–23', 'BIS Innovation Hub prototype links Eurosystem TIPS with Malaysia and Singapore test systems', C['violet']),
            ('Jul 2024', 'Blueprint completed; India joins for the live-implementation phase', C['violet']),
            ('2025', 'Nexus Global Payments (NGP) incorporated in Singapore by IN, MY, PH, SG, TH central banks', C['cyan']),
            ('Feb 2026', 'Bank Indonesia becomes sixth member; PayNet–NETS joint venture named technical operator', C['cyan']),
            ('2027 (target)', 'First live cross-border payments targeted — not guaranteed', C['green'])]))
        l, r = st.columns([1.25, 1])
        with l:
            live_map(R.nexus_network(ctx.g), route=['MY-E', R.GATEWAY, 'IN-E'], mode='route', height=420,
                     title='Conceptual hub-and-spoke IPS interlinking (members highlighted by the gateway links)')
        with r:
            inf = R.load_infrastructure()
            inf['market'] = inf.market.map(fmt_country)
            st.dataframe(inf[['market', 'domestic_fast_payment_system', 'launch_year', 'nexus_status_dec_2026']], hide_index=True, width='stretch', height=420)
        st.caption('Nexus connects domestic instant payment systems through one standard link per country instead of many bilateral links; '
                   'BIS describes payments completing within about 60 seconds in most cases. ASEAN had 29 QR / instant-payment linkages by Dec 2025 '
                   'and 36.2 million cross-border QR payments worth US$716.4 million in 2025. Sources in `data/benchmarks/SOURCES.md` and `docs/RESEARCH.md`.')
    with t4:
        st.warning('Conceptual what-if built from public descriptions of IPS interlinking. Fees, limits, FX spread and timings are **illustrative '
                   'assumptions you can change**, not the Nexus rulebook. The speed advantage comes mostly from 24/7 instant-payment hops '
                   'versus the fictional correspondent operating windows — it is assumed, not measured.', icon='⚠️')
        with st.container(border=True):
            label('Payment')
            a, b, c, d = st.columns(4)
            members = list(R.NEXUS_MEMBERS)
            src = a.selectbox('Sending market', members, index=members.index('MY'), format_func=fmt_country, key='nx_src')
            dst_opts = [m for m in members if m != src]
            dst = b.selectbox('Receiving market', dst_opts, index=dst_opts.index('IN') if 'IN' in dst_opts else 0, format_func=fmt_country, key='nx_dst' + src)
            amount = c.number_input('Amount (MYR equivalent)', 100.0, 250000.0, 2000.0, 100.0, key='nx_amt')
            when = d.selectbox('Initiation time (UTC)', ['Tue 02:00', 'Tue 10:00', 'Fri 16:00', 'Sat 10:00'], index=2, key='nx_when')
            label('Illustrative Nexus-style assumptions', C['amber'])
            a, b, c, d = st.columns(4)
            fee = a.number_input('Flat fee (RM)', 0.0, 50.0, 1.0, 0.5, key='nx_fee')
            spread = b.number_input('FX spread (%)', 0.0, 3.0, 0.5, 0.1, key='nx_spread')
            cap = c.number_input('Per-payment cap (RM)', 1000.0, 250000.0, 20000.0, 1000.0, key='nx_cap')
            deadline = d.select_slider('Deadline', [10, 60, 240, 1440], 60, format_func=lambda m: f'{m} min' if m < 60 else f'{m // 60} h', key='nx_deadline')
        ts = {'Tue 02:00': '2025-03-04T02:00Z', 'Tue 10:00': '2025-03-04T10:00Z', 'Fri 16:00': '2025-03-07T16:00Z', 'Sat 10:00': '2025-03-08T10:00Z'}[when]
        res = R.compare_nexus(ctx.g, src, dst, amount, ts, n=3000, seed=ctx.seed, deadline_minutes=deadline,
                              a=R.NexusAssumptions(fee_myr=fee, fx_spread_pct=spread, per_payment_limit_myr=cap))
        co, nx = res['correspondent'], res['nexus']
        k = st.columns(4)
        k[0].markdown(kpi_card('Correspondent median', f"{co['p50']/60:.1f} h", f"P90 {co['p90']/60:.1f} h · {' → '.join(co['path'])}"), unsafe_allow_html=True)
        k[1].markdown(kpi_card(f'Correspondent on time ({deadline} min)', f"{co['on_time_probability']:.0%}", f"fee RM {co['fee_myr']:.2f} ({co['fee_note']})"), unsafe_allow_html=True)
        if nx:
            k[2].markdown(kpi_card('Nexus-style median', f"{nx['p50']:.1f} min", f"P99 {nx['p99']:.1f} min · 24/7 IPS hops", tone='up'), unsafe_allow_html=True)
            k[3].markdown(kpi_card(f'Nexus-style on time ({deadline} min)', f"{nx['on_time_probability']:.0%}", f"cost RM {nx['fee_myr']:.2f} ({nx['fee_note']})", tone='up'), unsafe_allow_html=True)
            plot(charts.ecdf_chart({k_: v.total_minutes for k_, v in res['sims'].items()}, deadline, colors=[C['amber'], C['green']], log_x=True), key='nx_ecdf')
        else:
            k[2].markdown(kpi_card('Nexus-style link', 'Not eligible', res.get('nexus_reason', '')), unsafe_allow_html=True)
        st.caption('Both paths use the same Monte Carlo engine and random seed (Resilience lab). The correspondent path uses the fictional network, '
                   'operating windows and liquidity rules; the IPS hops are treated as always open with negligible queueing.')
    footer()
