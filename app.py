"""FlowBridge AI Streamlit dashboard. Run from project root: streamlit run app.py.

Presentation shell only: each page lives in flowbridge/views/, all logic in flowbridge/.
"""
import streamlit as st
from flowbridge.ui_theme import C, CSS, register_plotly_template
from flowbridge.views.common import Ctx, html, load_demo
from flowbridge.views import overview, executive, route, network, scenario, resilience, messages, research, evaluation
from flowbridge.views.workflow import banner

st.set_page_config(page_title='FlowBridge AI', page_icon='🌐', layout='wide', initial_sidebar_state='expanded')
st.markdown(CSS, unsafe_allow_html=True)
register_plotly_template()

PAGES = {'🌐  Overview': overview, '📈  Executive summary': executive, '🧭  Route optimizer': route,
         '🕸️  Network intelligence': network, '⚡  Scenario lab': scenario, '🛡️  Resilience lab': resilience,
         '🧾  Message intelligence': messages, '🔬  Research & benchmarks': research, '📊  Model evaluation': evaluation}

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    html(f'''<div style="display:flex;align-items:center;gap:12px;margin:4px 0 18px">
      <svg width="40" height="40" viewBox="0 0 40 40"><defs><linearGradient id="fbg" x1="0" x2="1" y1="0" y2="1">
      <stop offset="0" stop-color="{C['cyan']}"/><stop offset="1" stop-color="{C['violet']}"/></linearGradient></defs>
      <rect width="40" height="40" rx="11" fill="#11173F"/><path d="M7 27 Q20 6 33 27" stroke="url(#fbg)" stroke-width="3.2" fill="none" stroke-linecap="round"/>
      <path d="M7 30 H33" stroke="url(#fbg)" stroke-width="2.4" stroke-linecap="round"/><circle cx="20" cy="16.5" r="2.6" fill="{C['cyan']}"/></svg>
      <div><div style="font-weight:800;font-size:1.15rem;letter-spacing:-.01em">FlowBridge <span style="color:{C['violet_l']}">AI</span></div>
      <div style="color:{C['muted']};font-size:.68rem;letter-spacing:.14em;font-weight:600">PAYMENT INTELLIGENCE</div></div></div>''')
    page = PAGES[st.radio('Workspace', list(PAGES), label_visibility='collapsed',key='_workspace')]
    st.divider()
    n = st.selectbox('Synthetic dataset size', [4000, 12000, 25000], index=1, help='Rows generated locally; models retrain per size.')
    seed = 42
    html(f'''<div class="fb-card" style="padding:14px 16px;margin-top:14px">
      <div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:.88rem"><span class="fb-dot"></span>Simulation mode</div>
      <div style="color:{C['muted']};font-size:.76rem;margin-top:6px;line-height:1.45">Fixed seed {seed}. No live bank, SWIFT or FX connections.
      Every institution ID, fee, timing and link is fictional.</div></div>''')

df, bundle, g = load_demo(n, seed)
banner()
page.render(Ctx(df, bundle, g, n, seed))
