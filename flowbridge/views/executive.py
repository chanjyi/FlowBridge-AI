"""Executive summary page (Phase 6): one-glance KPIs vs G20 targets, insights, risk register, model health, brief."""
import re
import pandas as pd
import streamlit as st
from ..reports import executive_brief
from ..ui_theme import C, kpi_card, section
from .common import html, page_header, footer, executive_facts, live_map


def _insights(f):
    s, r = f['sim'], f['rpw']
    out = [f"{s['within_1h']:.1%} of synthetic transactions arrive within an hour. The G20 retail target is {f['g20_1h_target']:.0f}%; "
           f"the reported {f['g20_kpi_year']} industry KPI is {f['g20_1h_kpi']:.1f}%. "
           f"Different transaction/service denominators prevent a measured performance comparison.",
           f"In the 29 selected World Bank corridors, {r['share_above_3pct']:.0%} cost more than 3% for USD 200 "
           f"and {r['share_above_5pct']:.0%} exceed 5% — from {r['min_pct']:.2f}% ({r['cheapest']}) to {r['max_pct']:.2f}% ({r['most_expensive']}).",
           f"Operating windows dominate delay: a Friday 16:00 UTC Malaysia → Germany payment has a median of {f['fri_p50_h']:.0f} h versus "
           f"{f['tue_p50_h']:.1f} h on a Tuesday morning, with {f['fri_window_h']:.0f} h spent waiting for windows.",
           f"Concentration risk: {f['top_hub']} sits on the fastest route of {f['top_hub_share']:.0%} of corridors. The most damaging single-hub "
           f"failure is {f['cascade_hub']}: it {_cascade_phrase(f)} and leaves {f['cascade_unserved']:.0%} of demand without a route (spare capacity α = 1.0).",
           f"Message quality matters: a missing end-to-end reference adds about {f['msg_extra_min']:+.0f} minutes to the predicted duration on MY → DE.",
           (f"A conceptual Nexus-style instant link would move MY → IN from a {f['nexus_corr_p50_h']:.0f} h median (Friday) to about "
            f"{f['nexus_p50_min']:.0f} min — by assumption of 24/7 instant hops, not a measured result.") if f['nexus_p50_min'] else '',
           f"On the synthetic holdout: duration error {f['duration_mae']:.1f} min vs {f['duration_base_mae']:.1f} min baseline, "
           f"calibration error {f['ece_raw']:.3f} → {f['ece_cal']:.3f}, and 80% intervals cover {f['coverage']:.0%}."]
    return [i for i in out if i]


def _cascade_phrase(f):
    others = [h for h in f['cascade_failed'] if h != f['cascade_hub']]
    return f"overloads {', '.join(others)}" if others else 'causes no further hub failure'


def _risks(f):
    return [{'risk': 'Hub concentration', 'evidence': f"{f['top_hub']} on {f['top_hub_share']:.0%} of fastest routes", 'severity': 'High',
             'mitigation': 'Pre-agree node-disjoint backup routes (Route optimizer → Alternatives)'},
            {'risk': 'Cascading hub failure', 'evidence': f"Worst single-hub loss ({f['cascade_hub']}) → {len(f['cascade_failed'])} hubs down, {f['cascade_disconnected']} corridors cut",
             'severity': 'High', 'mitigation': 'Spare capacity on lightly used hubs; additional direct links for isolated markets'},
            {'risk': 'Weekend / cut-off delays', 'evidence': f"Friday median {f['fri_p50_h']:.0f} h vs Tuesday {f['tue_p50_h']:.1f} h",
             'severity': 'Medium', 'mitigation': 'Time-aware routing; 24/7 instant-payment links where eligible'},
            {'risk': 'Defective messages', 'evidence': f"+{f['msg_extra_min']:.0f} min predicted for missing reference", 'severity': 'Medium',
             'mitigation': 'Pre-validation against the pinned schema and business rules before release'},
            {'risk': 'High real corridor costs', 'evidence': f"{f['rpw']['share_above_5pct']:.0%} of benchmarked corridors above 5%", 'severity': 'Medium',
             'mitigation': 'Cost transparency per route; compare providers; IPS links for small values'},
            {'risk': 'Model extrapolation', 'evidence': f"{f['ood_rate']:.1%} of test inputs flagged unusual; stress settings outside training ranges",
             'severity': 'High', 'mitigation': 'Synthetic-only validity; evaluate outcome shifts even when input OOD checks remain quiet'}]


def render(ctx):
    page_header('Executive summary', 'Current payment investigation, published benchmark context, simulated risks and model health.')
    from .workflow import case_brief
    from ..research import RPW_ATTRIBUTION
    case=case_brief(ctx)
    with st.expander('Current payment case and backup plan',expanded=True):
        # Demote the brief's Markdown headings on screen so they stay below the page title; the download keeps them.
        st.markdown(re.sub(r'^(#{1,2}) ', lambda m: '#' * (len(m.group(1)) + 3) + ' ', case, flags=re.M))
        st.download_button('Download current payment case (.md)',case,'payment_case.md','text/markdown')
    st.caption('The overview below uses the full dataset and fixed demonstration scenarios. '+RPW_ATTRIBUTION+'.')
    f = executive_facts(ctx.n, ctx.seed); s, r = f['sim'], f['rpw']
    k = st.columns(4)
    k[0].markdown(kpi_card('Delivered within 1 hour', f"{s['within_1h']:.1%}", 'synthetic transactions · not a G20 attainment measure', tone='down'), unsafe_allow_html=True)
    k[1].markdown(kpi_card('Real corridor cost (USD 200)', f"{r['mean_pct']:.2f}%", f"World Bank RPW · {r['share_above_5pct']:.0%} of corridors above 5%", tone='down'), unsafe_allow_html=True)
    k[2].markdown(kpi_card('Network concentration', f"{f['top_hub_share']:.0%}", f"of fastest routes use {f['top_hub']}", tone='down'), unsafe_allow_html=True)
    k[3].markdown(kpi_card('Model calibration error', f"{f['ece_cal']:.3f}", f"from {f['ece_raw']:.3f} raw · intervals cover {f['coverage']:.0%}", tone='up'), unsafe_allow_html=True)
    l, rr = st.columns([1.35, 1])
    with l:
        html(section('Key insights', 'generated from computed facts'))
        for i, text in enumerate(_insights(f), 1):
            html(f'<div class="fb-check"><span style="color:{C["cyan"]};font-weight:800">{i}</span><div>{text}</div></div>')
    with rr:
        html(section('Where the network concentrates', 'live simulated flows'))
        live_map(ctx.g, ctx.df, height=360, title='Simulated flows')
    html(section('Risk register', 'simulation-based'))
    risks = _risks(f)
    st.dataframe(pd.DataFrame(risks), hide_index=True, width='stretch', column_config={
        'risk': 'Risk', 'evidence': st.column_config.TextColumn('Evidence (computed)', width='large'), 'severity': 'Severity',
        'mitigation': st.column_config.TextColumn('Mitigation idea', width='large')})
    md = executive_brief(f, _insights(f), risks)
    st.download_button('⬇ Download executive brief (.md)', md, 'flowbridge_executive_brief.md', 'text/markdown', type='primary')
    st.caption('Insights are deterministic templates filled with computed values. Real figures: World Bank RPW (CC BY 4.0) and FSB/G20 KPIs; everything else is synthetic.')
    footer()
