"""Message intelligence page (Phase 4): schema + business-rule validation, anomaly monitor, investigation briefs."""
import pandas as pd
import hashlib
import re
import streamlit as st
from ..data import FEATURES
from ..network import COUNTRIES
from ..messages import analyse_message, example_messages, SCHEMA_VERSION, load_schema
from ..model import predict
from ..optimizer import message_delay_impact
from ..reports import transaction_brief, message_brief
from .. import charts
from ..ui_theme import C, kpi_card, section, check_row
from .common import (plot, html, page_header, footer, fmt_country, cached_anomaly, cached_detector_comparison)

STATUS_COLOR = {'Pass': C['green'], 'Review': C['amber'], 'Blocked': C['red']}


def _validate_tab(ctx):
    bundle, g = ctx.bundle, ctx.g
    schema, status = load_schema()
    st.caption(f'Schema layer: {status}. Business layer: FlowBridge demo rules. Passing both ≠ ISO 20022 compliance.')
    a, b, c = st.columns([1, 1, 1.6])
    src = a.selectbox('Example sender market', list(COUNTRIES), format_func=fmt_country, key='msg_src')
    dsts = [k for k in COUNTRIES if k != src]
    dst = b.selectbox('Example receiver market', dsts, index=dsts.index('DE') if 'DE' in dsts else 0, format_func=fmt_country, key='msg_dst' + src)
    examples = example_messages(src, dst)
    choice = c.selectbox('Load an example (fictional identifiers)', list(examples), key='msg_choice')
    l, r = st.columns([1.15, 1])
    with l:
        xml = st.text_area(f'Paste fictional {SCHEMA_VERSION} XML only', value=examples[choice], height=420, key=f'xml_{src}_{dst}_{choice}')
        uploaded=st.file_uploader('Or upload fictional XML (100 KB maximum)',type=['xml'],key='xml_upload')
        if uploaded is not None: xml=uploaded.getvalue()
        fingerprint=hashlib.sha256(xml.encode('utf-8') if isinstance(xml,str) else xml).hexdigest()
        run = st.button('Validate & classify', type='primary', width='stretch')
    if run:
        st.session_state['msg_analysis'] = analyse_message(xml)
        st.session_state['msg_fingerprint']=fingerprint
    res = st.session_state.get('msg_analysis') if st.session_state.get('msg_fingerprint')==fingerprint else None
    with r:
        if res is None:
            st.info('Validate the current XML to see results. Editing the message invalidates the previous analysis.'); return
        col = STATUS_COLOR[res['status']]; f = res['findings']
        html(f'''<div class="fb-card" style="border-color:{col}"><div class="fb-kpi-label">Overall status</div>
            <div class="fb-kpi-value" style="color:{col}">{res['status']}</div>
            <div class="fb-kpi-sub">{len(f)} finding(s) · schema valid: {res['schema_valid']} · model message condition: <b>{res['model_issue']}</b></div></div>''')
        html(section('Two-layer results', SCHEMA_VERSION))
        for layer, title in (('parse', 'Hardened parsing'), ('schema', 'Schema layer (pinned XSD)'), ('business', 'Business rules (FlowBridge demo)')):
            sub = f[f.layer == layer]
            if layer == 'parse' and sub.empty: html(check_row(True, 'Parsed safely: size limit, no DTD, no entities, no network')); continue
            if layer == 'schema' and res['schema_valid'] is None and sub.empty: continue
            if sub.empty: html(check_row(True, f'{title}: no findings'))
            for row in sub.itertuples():
                code = f' · code {row.indicative_reason_code}' if row.indicative_reason_code else ''
                html(check_row(row.severity != 'Blocking', f'[{row.severity} · {row.category}{code}] {row.message}'))
        facts = res['facts']; s_, d_ = facts.get('source', src), facts.get('destination', dst)
        impact = None
        if s_ in COUNTRIES and d_ in COUNTRIES and s_ != d_:
            from .workflow import payment,timestamp
            ccy = facts.get('currency')
            ccy = ccy if isinstance(ccy, str) and re.fullmatch('[A-Z]{3}', ccy) else 'invalid or missing currency code'
            amt = facts.get('amount')
            amt = f'{amt:,.2f}' if isinstance(amt, (int, float)) else 'unknown amount'
            st.caption(f"XML settlement amount: {amt} {ccy}. "
                       'No currency conversion is performed. The illustration below uses a separate MYR-equivalent input.')
            demo_amount=st.number_input('Delay illustration amount (MYR equivalent)',100.0,250000.0,
                                       float(payment()['amount']),100.0,key='msg_demo_amount')
            impact = message_delay_impact(g, bundle, s_, d_, demo_amount,timestamp(),res['model_issue'])
            if impact is not None: impact['illustrative_amount_myr']=demo_amount
        if impact and impact['issue'] == 'none':
            st.metric(f"Predicted duration, {s_} → {d_} (clean message)", f"{impact['base_minutes']:.0f} min")
        elif impact:
            k = st.columns(2)
            k[0].metric(f'Predicted duration if repaired ({s_} → {d_})', f"{impact['base_minutes']:.0f} min")
            k[1].metric(f"Predicted with '{impact['issue']}'", f"{impact['issue_minutes']:.0f} min",
                        f"{impact['issue_minutes'] - impact['base_minutes']:+.0f} min", delta_color='inverse')
            st.caption('Same fastest-predicted path; only the message condition changes. Association in synthetic data, not a causal estimate.')
        st.download_button('⬇ Download message investigation brief (.md)', message_brief(res, impact), 'message_brief.md', 'text/markdown')
    if len(res['findings']):
        with st.expander('All findings (table)'):
            st.dataframe(res['findings'], hide_index=True, width='stretch')
    st.caption('Indicative reason codes are a teaching mapping (FF01 format, AM12 amount, AM03 currency, RC01 agent identifier, DT01 date); '
               'verify against the current ISO external code sets before reuse.')


def _anomaly_tab(ctx):
    n, seed = ctx.n, ctx.seed
    a, b = st.columns(2)
    method = a.selectbox('Detector', ['robust_z', 'isolation_forest', 'ensemble'], key='an_method',
                         format_func=lambda m: {'robust_z': 'Robust z-score (default, interpretable)', 'isolation_forest': 'Isolation forest (multivariate)',
                                                'ensemble': 'Ensemble (mean percentile)'}[m])
    flag_rate = b.select_slider('Training flag-rate target', [0.005, 0.01, 0.02, 0.05], 0.02, format_func=lambda v: f'{v:.1%}',key='an_rate')
    suite=st.selectbox('Anomaly evaluation suite',['extreme','contextual','temporal'],key='an_suite')
    det, scored, m = cached_anomaly(n, seed, method, flag_rate,suite)
    k = st.columns(4)
    k[0].markdown(kpi_card('Detection average precision', f"{m['pr_auc']:.2f}", f"chance level {m['injected']/m['test_rows']:.3f}"), unsafe_allow_html=True)
    k[1].markdown(kpi_card('Recall at threshold', f"{m['recall_at_threshold']:.0%}", f"{m['injected']} injected test anomalies"), unsafe_allow_html=True)
    k[2].markdown(kpi_card('Precision at threshold', f"{m['precision_at_threshold']:.0%}", f"{m['flagged']} flagged of {m['test_rows']:,}"), unsafe_allow_html=True)
    k[3].markdown(kpi_card('False-positive rate', f"{m['false_positive_rate']:.1%}", 'clean transfers flagged', tone='down'), unsafe_allow_html=True)
    plot(charts.anomaly_scatter(scored), key='an_scatter')
    st.caption('Filled markers = flagged. Many false positives are genuine heavy-tail delays produced by the generator — a realistic review burden.')
    l, r = st.columns(2)
    with l:
        html(section('Recall by injected type'))
        st.dataframe(pd.DataFrame([{'type': k_, 'recall': v} for k_, v in m['recall_by_type'].items()]), hide_index=True, width='stretch',
                     column_config={'recall': st.column_config.ProgressColumn(min_value=0., max_value=1., format='percent')})
    with r:
        html(section('Detector comparison', 'same split and training flag-rate target'))
        comp = cached_detector_comparison(n, seed, flag_rate,suite)
        st.dataframe(comp[['method', 'pr_auc', 'precision_at_k', 'recall_at_threshold', 'false_positive_rate']], hide_index=True, width='stretch',
                     column_config={c: st.column_config.NumberColumn(format='%.3f') for c in ['pr_auc', 'precision_at_k', 'recall_at_threshold', 'false_positive_rate']})
    st.caption(f"Observed test flag rate: {m['observed_flag_rate']:.1%}; a training quantile threshold does not enforce a test review budget. "
               'Average precision is sklearn AP. Extremes favor per-feature rules; contextual cases reverse duration/load relationships within normal marginal ratios; '
               'temporal cases add moderate consecutive corridor delays. Detectors score rows independently and do not model temporal history. '
               'All labels are injected in the later test window; no fraud or AML conclusion follows.')


def _report_tab(ctx):
    bundle, n, seed = ctx.bundle, ctx.n, ctx.seed
    method = st.session_state.get('an_method', 'robust_z')
    det, scored, _ = cached_anomaly(n, seed, method,st.session_state.get('an_rate',0.02),st.session_state.get('an_suite','extreme'))
    top = scored.sort_values('anomaly_score', ascending=False).head(40)
    opts = list(top.index)
    pick = st.selectbox('Transaction to investigate (top 40 by anomaly score)', opts,
                        format_func=lambda i: f"{scored.loc[i,'transaction_id']} · {scored.loc[i,'source']}→{scored.loc[i,'destination']} · "
                                              f"score {scored.loc[i,'anomaly_score']:.2f}{' · injected ' + scored.loc[i,'injected'] if scored.loc[i,'injected'] else ''}")
    row = scored.loc[pick]
    exp = predict(bundle, [row[FEATURES].to_dict()]).iloc[0]
    md = transaction_brief(row, row, det.drivers(scored.loc[[pick]]), exp, method)
    with st.container(border=True):
        st.markdown(md)
    st.download_button('⬇ Download investigation brief (.md)', md, f"brief_{row['transaction_id']}.md", 'text/markdown')


def render(ctx):
    page_header('Message intelligence', f'Version-pinned ISO 20022 {SCHEMA_VERSION} schema checks, payment error classification, '
                'anomaly monitoring and generated investigation briefs.')
    t1, t2, t3 = st.tabs(['Validate & classify', 'Anomaly monitor', 'Investigation brief'])
    with t1: _validate_tab(ctx)
    with t2: _anomaly_tab(ctx)
    with t3: _report_tab(ctx)
    footer()
