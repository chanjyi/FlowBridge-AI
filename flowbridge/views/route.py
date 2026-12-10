"""Route optimizer page: ranking, uncertainty, alternatives, settlement check and explanation."""
import streamlit as st
from ..optimizer import rank_routes, explain_alternatives, backup_route
from ..settlement import settlement_timeline, liquidity_issues
from .. import charts
from ..ui_theme import route_chain, section
from .common import (plot, html, page_header, footer, payment_controls, weights_controls, path_steps, route_table,
                     explanation_chart, route_explanation, ood_warning, label, live_map, no_route_help)


def render(ctx):
    bundle, g, n, seed = ctx.bundle, ctx.g, ctx.n, ctx.seed
    page_header('Route optimizer', 'Compare eligible fictional routes against your speed, cost and delay-risk priorities — with uncertainty.')
    with st.container(border=True):
        label('Simulated payment request')
        source, dest, amount, ts, issue = payment_controls('route')
        weights = weights_controls('route')
    ranked, features = rank_routes(g, bundle, source, dest, amount, ts, weights, message_issue=issue)
    st.caption('Eligibility: directed correspondent links, at most three hops, available nodes, and fictional liquidity limits. '
               'Currencies describe market pairs; no FX/settlement-currency feasibility is verified. Closed windows cause waits in the separate settlement model.')
    if ranked.attrs.get('rejected_routes'):
        with st.expander('Routes rejected by liquidity constraints'):
            st.dataframe(ranked.attrs['rejected_routes'],hide_index=True,width='stretch')
    if ranked.empty:
        no_route_help(g, source, dest, amount, key='route_use_cap'); footer(); return
    # Compare with the next-best eligible route (the realistic alternative), not the worst-ranked one,
    # so the headline deltas do not overstate the benefit of the recommendation.
    best = ranked.iloc[0]
    runner = ranked.iloc[1] if len(ranked) > 1 else best
    bp, wp = best.route.split(' > '), runner.route.split(' > ')
    ood_warning(bundle, features[best.route])
    l, r = st.columns(2)
    with l:
        if len(ranked) > 1:
            html(route_chain(path_steps(g, wp), good=False, title='Next-best eligible route (rank 2)',
                             chips=(f'{runner.predicted_minutes:.0f} min', f'RM {runner.predicted_fee_myr:.2f}', f'{runner.delay_probability:.0%} delay risk')))
        else:
            st.info('Only one eligible route for this payment, so there is no alternative to compare. '
                    + (f"{len(ranked.attrs['rejected_routes'])} other path(s) were rejected by liquidity limits (see above)." if ranked.attrs.get('rejected_routes') else ''))
    with r:
        html(route_chain(path_steps(g, bp), good=True, title='FlowBridge recommended eligible route',
                         chips=(f'{best.predicted_minutes:.0f} min ({best.minutes_p10:.0f}–{best.minutes_p90:.0f})',
                                f'RM {best.predicted_fee_myr:.2f}', f'{best.delay_probability:.0%} delay risk')))
    k = st.columns(4)
    k[0].metric('Predicted duration', f'{best.predicted_minutes:.0f} min', f'{best.predicted_minutes-runner.predicted_minutes:+.0f} min vs next-best' if len(ranked) > 1 else None,
                delta_color='inverse', help=f'80% conformal interval: {best.minutes_p10:.0f}–{best.minutes_p90:.0f} min')
    k[1].metric('Predicted fee', f'RM {best.predicted_fee_myr:.2f}', f'{best.predicted_fee_myr-runner.predicted_fee_myr:+.2f} vs next-best' if len(ranked) > 1 else None,
                delta_color='inverse', help=f'80% conformal interval: RM {best.fee_p10:.2f}–{best.fee_p90:.2f}')
    k[2].metric('Delay probability', f'{best.delay_probability:.1%}', f'{(best.delay_probability-runner.delay_probability)*100:+.1f} pts vs next-best' if len(ranked) > 1 else None,
                delta_color='inverse', help=f'Platt-calibrated; the same random forest before calibration gives {best.delay_probability_raw:.1%}')
    k[3].metric('Eligible paths', len(ranked), f'{int(ranked.pareto_efficient.sum())} Pareto efficient', delta_color='off')
    st.caption(f'80% prediction interval for the recommended route: {best.minutes_p10:.0f}–{best.minutes_p90:.0f} min and '
               f'RM {best.fee_p10:.2f}–{best.fee_p90:.2f} (split-conformal quantile regression; holdout coverage on the Model evaluation page). '
               f'Across all {len(ranked)} eligible paths, predicted duration ranges {ranked.predicted_minutes.min():.0f}–{ranked.predicted_minutes.max():.0f} min '
               f'and fee RM {ranked.predicted_fee_myr.min():.2f}–{ranked.predicted_fee_myr.max():.2f}.')
    html(section('Route on the fictional network', 'animated · green = recommended route'))
    live_map(g, route=bp, mode='route', height=440, title=f"Recommended route {' → '.join(bp)}")
    with st.expander('Interactive map (hover details, next-best route dashed)'):
        plot(charts.route_map(g, bp, alt_path=wp if len(ranked) > 1 else None, alt_name='Next-best eligible route'), key='route_map')
    t1, t2, t3, t4, t5, t6 = st.tabs(['Trade-off view', 'Uncertainty', 'Alternatives & backup', 'Settlement check', 'All candidates', 'Why this ETA?'])
    with t1:
        plot(charts.tradeoff_scatter(ranked), key='tradeoff')
        st.caption('Bubble size = calibrated delay probability. Pareto-efficient routes are not beaten on all three predicted outcomes by another candidate.')
    with t2:
        plot(charts.interval_chart(ranked), key='intervals')
        st.caption('Dot = point prediction (random forest). Bar = 80% split-conformal interval from gradient-boosted quantile models. '
                   'Overlapping bars mean the ranking between those routes is uncertain.')
    with t3:
        b = backup_route(ranked)
        if b is not None:
            html(route_chain(path_steps(g, b.route.split(' > ')), good=True, title='Node-disjoint backup route (shares no intermediary)',
                             chips=(f'{b.predicted_minutes:.0f} min', f'RM {b.predicted_fee_myr:.2f}', f'{b.delay_probability:.0%} delay risk')))
        else:
            st.info('No eligible route avoids every intermediary of the recommended route.')
        alt = explain_alternatives(ranked)
        if len(alt):
            alt['route'] = alt.route.str.replace(' > ', ' → ')
            st.dataframe(alt, hide_index=True, width='stretch', column_config={
                'rank': 'Rank', 'route': st.column_config.TextColumn('Alternative path', width='medium'),
                'score_gap': st.column_config.NumberColumn('Score gap ↓', format='%.3f'), 'pareto_efficient': st.column_config.CheckboxColumn('Pareto'),
                'why_not_chosen': st.column_config.TextColumn('Why not chosen (vs recommended)', width='large')})
        st.caption('Reasons compare predicted outcomes only. A Pareto-efficient alternative is better on at least one objective — your weights decide.')
    with t4:
        tl, total = settlement_timeline(g, bp, ts)
        liq = liquidity_issues(g, bp, amount)
        a, b2 = st.columns(2)
        a.metric('Base time incl. operating windows', f'{total/60:.1f} h', f"{tl.window_wait_min.sum()/60:.1f} h waiting for windows", delta_color='off')
        b2.metric('Liquidity limits on path', 'Exceeded' if liq else 'Within limits', ', '.join(i['where'] for i in liq) or 'none', delta_color='off')
        tl['arrive_utc'] = tl.arrive_utc.dt.strftime('%a %Y-%m-%d %H:%M')
        st.dataframe(tl, hide_index=True, width='stretch')
        st.caption('Deterministic walk using fictional base minutes and fictional Mon–Fri operating windows (Resilience lab simulates the full distribution). '
                   'The ML prediction above does not model windows; the two views are complementary.')
    with t5:
        route_table(ranked, 'routes')
        st.caption('Score = weighted sum of minutes/180, fee/50 and calibrated delay probability (weights normalised). Lower is better. Scales are illustrative.')
        st.download_button('⬇ Download ranked routes (CSV)', ranked.to_csv(index=False), 'simulated_routes.csv', 'text/csv')
    with t6:
        st.write("Local explanation of the recommended route's predicted duration.")
        if st.button('Compute local explanation', type='primary'):
            effects, meta = route_explanation(n, seed, features[best.route])
            st.markdown(f"**Method:** {meta['method']}")
            if 'base_minutes' in meta: st.caption(f"Base {meta['base_minutes']:.1f} min + SHAP contributions = {meta['prediction_minutes']:.1f} min")
            else: st.caption('Feature replacement sensitivity is not additive and is not SHAP.')
            plot(explanation_chart(effects), key='shap')
            st.caption('Associations in a synthetic model — not causal or real-world explanations. Currency and market fields are redundant by construction.')
    footer()
