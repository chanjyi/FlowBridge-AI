"""Overview page: hero map, KPIs, flows, transaction explorer."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from ..network import COUNTRIES, HUBS
from ..data import DELAY_THRESHOLD_MINUTES
from .. import charts
from ..ui_theme import C, kpi_card, section, sparkline_svg
from .common import plot, html, fmt_money, footer, live_map


def render(ctx):
    df, g = ctx.df, ctx.g
    last = df.timestamp_utc.max(); recent = df[df.timestamp_utc > last - np.timedelta64(7, 'D')]
    prior = df[(df.timestamp_utc <= last - np.timedelta64(7, 'D')) & (df.timestamp_utc > last - np.timedelta64(14, 'D'))]
    html(f'''<div class="fb-hero"><div><div class="fb-eyebrow">Cross-border payment intelligence · research prototype</div>
      <h1><span class="a">Smarter routes.</span> <span class="b">Predictable payments.</span></h1>
      <p>Fewer financial barriers — explainable route simulation across {len(COUNTRIES)} markets and {len(HUBS)} fictional correspondent hubs.</p></div>
      <div class="fb-live"><span class="fb-pill"><span class="fb-dot"></span>SIMULATION MODE · SYNTHETIC DATA</span>
      <div class="n">{len(recent):,}</div><div class="fb-kpi-sub">synthetic transfers · last 7 simulated days</div></div></div>''')
    live_map(g, df, height=500, title='Fictional correspondent network · live simulated flows',
             caption='Arcs are the 70 busiest synthetic corridors; moving dots are simulated payments.')
    with st.expander('Interactive map with hover details'):
        plot(charts.network_map(g, df, height=480), key='hero_map')

    def wow(cur, prev):
        if not prev: return '', None
        ch = cur / prev - 1; return f"{'▲' if ch >= 0 else '▼'} {abs(ch):.1%} vs prior simulated week", ('up' if ch >= 0 else 'down')
    daily_vol = charts.daily_series(df, 'amount_myr', 'sum'); daily_ok = 1 - charts.daily_series(df, 'delayed', 'mean')
    daily_med = charts.daily_series(df, 'duration_minutes', 'median')
    s1, t1 = wow(recent.amount_myr.sum(), prior.amount_myr.sum())
    ok_now, ok_prev = 1 - recent.delayed.mean(), 1 - prior.delayed.mean()
    k = st.columns(4)
    k[0].markdown(kpi_card('Total synthetic volume', fmt_money(df.amount_myr.sum()), s1, sparkline_svg(daily_vol), t1), unsafe_allow_html=True)
    k[1].markdown(kpi_card(f'On-time rate (≤{DELAY_THRESHOLD_MINUTES} min)', f'{1-df.delayed.mean():.1%}',
                           f"{'▲' if ok_now>=ok_prev else '▼'} {abs(ok_now-ok_prev)*100:.1f} pts vs prior week",
                           sparkline_svg(daily_ok, C['green'], bars=False), 'up' if ok_now >= ok_prev else 'down'), unsafe_allow_html=True)
    k[2].markdown(kpi_card('Median processing time', f'{df.duration_minutes.median():.0f} min', 'simulated end-to-end duration',
                           sparkline_svg(daily_med, C['cyan'], bars=False)), unsafe_allow_html=True)
    k[3].markdown(kpi_card('Markets · currencies', f'{len(COUNTRIES)} · {len({v[1] for v in COUNTRIES.values()})}',
                           f'{len(COUNTRIES)*(len(COUNTRIES)-1)} directed corridors · {g.number_of_edges()} fictional links',
                           sparkline_svg(df.source.value_counts().sort_index().to_numpy(), C['violet_l'])), unsafe_allow_html=True)
    st.caption(f'“Delayed” means simulated duration > {DELAY_THRESHOLD_MINUTES} minutes — an illustrative threshold, not a banking SLA. '
               f'Synthetic delay prevalence ({df.delayed.mean():.0%}) is a property of the generator, not a real-world rate.')

    html(section('Payment flow intelligence', 'synthetic transfers, top 60 corridors'))
    t1, t2, t3 = st.tabs(['Transfer flows', 'Processing time', 'Riskiest corridors'])
    with t1:
        plot(charts.flow_sankey(df), key='sankey')
        st.caption('Sending market → first correspondent hub (or direct bilateral link) → receiving market. Red links: delay rate above 72%.')
    with t2:
        fig = go.Figure(go.Histogram(x=df.duration_minutes, nbinsx=60, marker_color=C['violet'], opacity=.85,
                                     hovertemplate='%{x} min: %{y} transfers<extra></extra>'))
        fig.add_vline(x=DELAY_THRESHOLD_MINUTES, line=dict(color=C['amber'], dash='dash'),
                      annotation_text=f'{DELAY_THRESHOLD_MINUTES} min delay threshold', annotation_font_color=C['amber'])
        fig.update_layout(height=380, xaxis_title='Simulated duration (minutes)', yaxis_title='Transfers', bargap=.05)
        plot(fig, key='hist')
    with t3:
        corr = df.assign(corridor=df.source + ' → ' + df.destination).groupby('corridor').agg(
            transactions=('transaction_id', 'count'), delay_rate=('delayed', 'mean'), median_minutes=('duration_minutes', 'median')).reset_index()
        top = corr[corr.transactions >= 20].nlargest(12, 'delay_rate').sort_values('delay_rate')
        fig = go.Figure(go.Bar(x=top.delay_rate, y=top.corridor, orientation='h', marker=dict(color=top.delay_rate, colorscale=[[0, C['violet']], [1, C['red']]]),
                               customdata=np.stack([top.transactions, top.median_minutes], -1),
                               hovertemplate='%{y}<br>Delay rate %{x:.1%} · n=%{customdata[0]} · median %{customdata[1]:.0f} min<extra></extra>'))
        fig.update_layout(height=400, xaxis_tickformat='.0%', xaxis_title='Simulated delay rate (corridors with ≥20 transfers)')
        plot(fig, key='corridors')

    html(section('Transaction explorer', 'synthetic records — identifiers are fictional'))
    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([2, 2, 1.3, 1.3])
        q = f1.text_input('Search ID or route', placeholder='e.g. SIM-0001 or SG-H', label_visibility='collapsed')
        corridor_opts = sorted((df.source + ' → ' + df.destination).unique())
        pick = f2.multiselect('Corridor', corridor_opts, placeholder='All corridors', label_visibility='collapsed')
        status = f3.selectbox('Status', ['All statuses', 'On time', 'Delayed'], label_visibility='collapsed')
        issue_f = f4.selectbox('Message', ['All messages', 'none', 'format', 'missing_reference'], label_visibility='collapsed')
        view = df.assign(corridor=df.source + ' → ' + df.destination)
        if q: view = view[view.transaction_id.str.contains(q, case=False, regex=False) | view.route.str.contains(q, case=False, regex=False)]
        if pick: view = view[view.corridor.isin(pick)]
        if status != 'All statuses': view = view[view.delayed == (status == 'Delayed')]
        if issue_f != 'All messages': view = view[view.message_issue == issue_f]
        dates=st.date_input('Explorer date range (UTC)',value=(df.timestamp_utc.min().date(),df.timestamp_utc.max().date()),key='explorer_dates')
        if len(dates)==2:
            view=view[(view.timestamp_utc.dt.date>=dates[0])&(view.timestamp_utc.dt.date<=dates[1])]
        view = view.sort_values('timestamp_utc', ascending=False)
        table = pd.DataFrame({'Transaction': view.transaction_id, 'Time (UTC)': view.timestamp_utc.dt.strftime('%Y-%m-%d %H:%M'),
                              'Corridor': view.corridor, 'Route': view.route.str.replace(' > ', ' → '),
                              'Amount (RM)': view.amount_myr, 'Fee (RM)': view.fee_myr, 'Duration (min)': view.duration_minutes,
                              'Message': view.message_issue, 'Status': np.where(view.delayed == 1, '● Delayed', '● On time')}).head(500)
        styled = table.style.map(lambda v: f"color:{C['red'] if 'Delayed' in v else C['green']};font-weight:600", subset=['Status']) \
            .format({'Amount (RM)': '{:,.2f}', 'Fee (RM)': '{:.2f}', 'Duration (min)': '{:.0f}'})
        st.dataframe(styled, hide_index=True, width='stretch', height=380)
        a, b = st.columns([3, 1])
        a.caption(f'Showing {len(table):,} of {len(view):,} matching synthetic records (newest first, max 500 displayed).')
        st.caption('Explorer filters affect this table and its filtered download. Network KPIs above retain the full dataset.')
        if not view.empty:
            from .workflow import use_transaction
            pick_tx=st.selectbox('Payment to investigate',view.transaction_id.head(500).tolist(),key='selected_case')
            row=view[view.transaction_id==pick_tx].iloc[0].to_dict()
            st.button('Investigate selected payment',on_click=use_transaction,args=(row,),type='primary')
        st.download_button('Download filtered transactions (CSV)',view.to_csv(index=False),'filtered_transactions.csv','text/csv')
        b.download_button('⬇ Download full synthetic dataset', df.to_csv(index=False), 'synthetic_transactions.csv', 'text/csv', width='stretch')
    footer()

