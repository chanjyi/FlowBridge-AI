"""Model evaluation page (Phase 2): holdout, calibration, intervals, model comparison, rolling validation."""
import json
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from .. import charts
from ..ui_theme import C, kpi_card, section
from .common import plot, html, page_header, footer, cached_comparison, cached_rolling

RECORDED = Path(__file__).resolve().parents[2] / 'docs' / 'advanced_evaluation.json'


def render(ctx):
    m, seed = ctx.bundle.metrics, ctx.seed; dl = m['delay']; cal = dl['calibration']
    page_header('Model evaluation', 'Chronological holdout, calibration, conformal intervals, model-family comparison and rolling validation — synthetic data only.')
    def gain(model, base): return f'{(1-model/base):.0%} lower than median baseline' if base else ''
    k = st.columns(4)
    k[0].markdown(kpi_card('Duration MAE', f"{m['duration']['mae']:.1f} min", gain(m['duration']['mae'], m['duration']['baseline_mae']), tone='up'), unsafe_allow_html=True)
    k[1].markdown(kpi_card('Delay average precision', f"{dl['pr_auc']:.3f}", f"baseline (prevalence) {dl['baseline_pr_auc']:.3f}", tone='up'), unsafe_allow_html=True)
    k[2].markdown(kpi_card('Calibration error (ECE)', f"{cal['scores']['platt']['ece']:.3f}", f"same base RF before calibration {cal['scores']['raw_fit_window']['ece']:.3f}", tone='up'), unsafe_allow_html=True)
    k[3].markdown(kpi_card('80% interval coverage', f"{m['intervals']['duration']['cqr_coverage']:.1%}",
                           f"duration · uncorrected quantiles {m['intervals']['duration']['qr_coverage_uncorrected']:.1%}", tone='up'), unsafe_allow_html=True)
    st.caption(f"Train {m['train_rows']:,} rows through {pd.Timestamp(m['train_end']):%Y-%m-%d %H:%M} UTC (fit {cal['fit_rows']:,} + calibration {cal['calibration_rows']:,}) · "
               f"Test {m['test_rows']:,} rows from {pd.Timestamp(m['test_start']):%Y-%m-%d %H:%M} UTC · prevalence {dl['test_prevalence']:.1%} · seed {seed}. "
               'The test window is never used for fitting, tuning or selection.')
    t1, t2, t3, t4, t5 = st.tabs(['Holdout vs baseline', 'Probability calibration', 'Uncertainty intervals', 'Model comparison', 'Rolling & multi-seed'])
    with t1:
        l, r = st.columns(2)
        for col, key, title in [(l, 'duration', 'Duration (minutes)'), (r, 'fee', 'Fee (MYR)')]:
            v = m[key]
            fig = go.Figure([go.Bar(name='Random forest', x=['MAE', 'RMSE'], y=[v['mae'], v['rmse']], marker_color=C['violet']),
                             go.Bar(name='Train median', x=['MAE', 'RMSE'], y=[v['baseline_mae'], v['baseline_rmse']], marker_color='rgba(141,148,184,.55)')])
            fig.update_layout(barmode='group', title=title, height=320, legend=dict(orientation='h', y=1.12, x=.5))
            with col: plot(fig, key='reg_' + key)
        rows = [('F1 @ 0.5', dl['f1'], dl['baseline_f1']), ('Precision @ 0.5', dl['precision'], None), ('Recall @ 0.5', dl['recall'], None),
                ('PR-AUC (average precision)', dl['pr_auc'], dl['baseline_pr_auc']), ('Brier loss ↓', dl['brier'], dl['baseline_brier'])]
        st.dataframe(pd.DataFrame(rows, columns=['Delay metric (raw RF)', 'Random forest', 'Baseline']), hide_index=True, width='stretch',
                     column_config={'Random forest': st.column_config.NumberColumn(format='%.3f'), 'Baseline': st.column_config.NumberColumn(format='%.3f')})
    with t2:
        l, r = st.columns([1.3, 1])
        with l: plot(charts.reliability_compare(dl['reliability_fit_window'], dl['reliability_calibrated']), key='rel')
        with r:
            sc = pd.DataFrame(cal['scores']).T.reset_index().rename(columns={'index': 'probabilities'})
            sc['probabilities'] = sc.probabilities.map({'raw_full_train': 'Raw RF (full train)', 'raw_fit_window': 'Raw RF (fit window)',
                                                        'platt': 'Platt (used in app)', 'isotonic': 'Isotonic'})
            st.dataframe(sc, hide_index=True, width='stretch', column_config={c: st.column_config.NumberColumn(format='%.4f') for c in ['brier', 'log_loss', 'ece', 'pr_auc']})
            st.caption(f"Calibrator fitted on the {cal['calibration_rows']:,}-row window from {cal['calibration_window_start'][:10]}, "
                       'after the fit window and before the test window. Platt scaling was chosen in advance; isotonic is shown for comparison.')
    with t3:
        iv = m['intervals']
        tab = pd.DataFrame([{'target': t, 'nominal': v['nominal'], 'conformal coverage': v['cqr_coverage'],
                             'uncorrected quantile coverage': v['qr_coverage_uncorrected'], 'mean width': v['mean_width'],
                             'conformal correction': v['conformal_correction']} for t, v in iv.items()])
        st.dataframe(tab, hide_index=True, width='stretch', column_config={
            'nominal': st.column_config.NumberColumn(format='percent'), 'conformal coverage': st.column_config.NumberColumn(format='percent'),
            'uncorrected quantile coverage': st.column_config.NumberColumn(format='percent'),
            'mean width': st.column_config.NumberColumn('mean width (min / RM)', format='%.2f'), 'conformal correction': st.column_config.NumberColumn(format='%.2f')})
        st.caption('P10/P90 gradient-boosted quantile models on the fit window, widened by a split-conformal correction from the calibration window '
                   '(conformalized quantile regression). Coverage is marginal (on average), not guaranteed per route, and assumes no distribution shift.')
    with t4:
        if st.button('Run model-family comparison', type='primary') or st.session_state.get('cmp_done'):
            st.session_state['cmp_done'] = True
            comp, attrs = cached_comparison(ctx.n, ctx.seed)
            l, r = st.columns([1, 1.25])
            with l: plot(charts.model_comparison_chart(comp), key='cmp')
            with r:
                st.dataframe(comp, hide_index=True, width='stretch', column_config={c: st.column_config.NumberColumn(format='%.3f')
                             for c in ['duration_mae', 'duration_rmse', 'fee_mae', 'delay_pr_auc', 'delay_brier', 'delay_ece']})
            if attrs.get('missing_libraries'): st.warning('Not installed, skipped: ' + ', '.join(attrs['missing_libraries']))
            st.caption('Fixed hyperparameters chosen in advance; same chronological split; no tuning on the holdout. Delay probabilities here are uncalibrated. '
                       'A single holdout comparison does not establish stability. The independent audit compares paired development windows across seeds.')
        else:
            st.info('Trains random forest, sklearn HistGradientBoosting, XGBoost and LightGBM plus two baselines on the same split. Runtime depends on hardware and cache.')
    with t5:
        if st.button('Run rolling-origin validation', type='primary') or st.session_state.get('roll_done'):
            st.session_state['roll_done'] = True
            roll = cached_rolling(ctx.n, ctx.seed)
            plot(charts.rolling_chart(roll), key='roll')
            st.dataframe(roll, hide_index=True, width='stretch')
        html(section('Recorded multi-seed stability', 'from `python -m flowbridge.cli --advanced`'))
        if RECORDED.exists():
            rec = json.loads(RECORDED.read_text(encoding='utf-8'))
            st.dataframe(pd.DataFrame(rec['seed_stability']), hide_index=True, width='stretch')
            st.caption(f"Recorded run: {rec['rows']:,} rows per seed. Each seed regenerates the synthetic data and retrains every model.")
        else:
            st.info('Run `python -m flowbridge.cli --advanced` to record multi-seed results.')
    st.download_button('⬇ Download evaluation JSON', json.dumps(m, indent=2), 'evaluation.json', 'application/json')
    footer()
