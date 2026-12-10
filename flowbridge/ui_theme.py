"""Visual system for the Streamlit dashboard: palette, CSS, Plotly template and HTML snippets.

Presentation only. Nothing here computes model outputs; every number shown is passed in.
"""
from html import escape
import plotly.graph_objects as go
import plotly.io as pio

C = {
    'bg': '#070A1C', 'panel': '#0E1330', 'panel2': '#121A3F', 'border': 'rgba(139,92,246,.22)',
    'text': '#E8EAF8', 'muted': '#8D94B8', 'violet': '#8B5CF6', 'violet_l': '#C4B5FD',
    'cyan': '#22D3EE', 'green': '#10B981', 'amber': '#F59E0B', 'red': '#F43F5E', 'blue': '#60A5FA',
}
COLORWAY = [C['violet'], C['cyan'], C['green'], C['amber'], C['blue'], C['red'], '#E879F9', '#A3E635']

CSS = f"""
<style>
@font-face {{ font-family: 'Inter'; font-style: normal; font-weight: 100 900; font-display: swap;
  src: url('app/static/fonts/inter-latin-wght-normal.woff2') format('woff2-variations'), url('app/static/fonts/inter-latin-wght-normal.woff2') format('woff2');
  unicode-range: U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD; }}
html, body, [class*="css"], .stApp {{ font-family: 'Inter', 'Segoe UI', system-ui, sans-serif; }}
.stApp {{ background: radial-gradient(1200px 600px at 75% -10%, rgba(139,92,246,.16), transparent 60%),
          radial-gradient(900px 500px at -10% 110%, rgba(34,211,238,.08), transparent 60%), {C['bg']}; }}
.block-container {{ padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1480px; }}
h1, h2, h3, h4 {{ letter-spacing: -.02em; color: {C['text']}; }}
[data-testid="stHeader"] {{ background: transparent; }}

/* Sidebar navigation */
section[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #0B1030 0%, #080B20 100%);
    border-right: 1px solid {C['border']}; }}
section[data-testid="stSidebar"] [role="radiogroup"] label {{ padding: .55rem .75rem; border-radius: 10px;
    margin-bottom: 2px; transition: background .15s ease; width: 100%; }}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover {{ background: rgba(139,92,246,.10); }}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked),
section[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] {{
    background: linear-gradient(90deg, rgba(139,92,246,.35), rgba(139,92,246,.08));
    box-shadow: inset 2px 0 0 {C['violet']}; }}
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child,
section[data-testid="stSidebar"] [data-baseweb="radio"] > div:first-child,
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:not([data-testid="stMarkdownContainer"]) {{ display: none !important; }}
section[data-testid="stSidebar"] [role="radiogroup"] p {{ font-size: .93rem; font-weight: 500; }}

/* Cards */
.fb-card {{ background: linear-gradient(160deg, rgba(23,30,72,.85), rgba(12,16,42,.85));
    border: 1px solid {C['border']}; border-radius: 16px; padding: 18px 20px; height: 100%;
    box-shadow: 0 0 0 1px rgba(255,255,255,.02), 0 18px 40px -24px rgba(139,92,246,.45); }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-color: {C['border']} !important; border-radius: 16px !important;
    background: rgba(14,19,48,.55); }}
.fb-kpi-label {{ color: {C['muted']}; font-size: .72rem; font-weight: 600; letter-spacing: .09em; text-transform: uppercase; }}
.fb-kpi-value {{ color: {C['text']}; font-size: 1.85rem; font-weight: 800; margin: 4px 0 2px; letter-spacing: -.02em; }}
.fb-kpi-sub {{ font-size: .8rem; color: {C['muted']}; }}
.fb-up {{ color: {C['green']}; font-weight: 600; }} .fb-down {{ color: {C['red']}; font-weight: 600; }}
.fb-spark {{ display: block; margin-top: 10px; }}

/* Hero */
.fb-hero {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; margin: 6px 0 14px; flex-wrap: wrap; }}
.fb-hero h1 {{ font-size: 2.35rem; font-weight: 800; margin: 0; line-height: 1.1; }}
.fb-hero h1 .a {{ color: {C['cyan']}; }} .fb-hero h1 .b {{ color: {C['violet_l']}; }}
.fb-hero p {{ color: {C['muted']}; margin: 6px 0 0; font-size: 1rem; }}
.fb-eyebrow {{ color: {C['violet_l']}; font-size: .72rem; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; }}
.fb-pill {{ display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px; border-radius: 999px;
    font-size: .74rem; font-weight: 600; letter-spacing: .04em; border: 1px solid {C['border']}; background: rgba(14,19,48,.8); color: {C['text']}; }}
.fb-dot {{ width: 8px; height: 8px; border-radius: 50%; background: {C['amber']}; box-shadow: 0 0 10px {C['amber']};
    animation: fbpulse 1.8s infinite; }}
.fb-dot.green {{ background: {C['green']}; box-shadow: 0 0 10px {C['green']}; }}
@keyframes fbpulse {{ 0% {{ opacity: 1 }} 50% {{ opacity: .35 }} 100% {{ opacity: 1 }} }}
.fb-live {{ text-align: right; }} .fb-live .n {{ font-size: 1.9rem; font-weight: 800; color: {C['text']}; }}

/* Section headings */
.fb-section {{ display: flex; align-items: baseline; justify-content: space-between; margin: 22px 0 8px; }}
.fb-section h3 {{ font-size: 1.08rem; font-weight: 700; margin: 0; }}
.fb-section span {{ color: {C['muted']}; font-size: .8rem; }}

/* Route chain (pitch diagram) */
.fb-chain {{ display: flex; align-items: center; justify-content: center; flex-wrap: nowrap; gap: 0; padding: 8px 0 2px; }}
.fb-node {{ flex: 1 1 0; min-width: 0; max-width: 170px; text-align: center; padding: 12px 8px; border-radius: 14px; border: 1.5px solid; }}
.fb-node .t, .fb-node .s {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.fb-node .t {{ font-weight: 700; font-size: .98rem; color: {C['text']}; }}
.fb-node .s {{ font-size: .72rem; color: {C['muted']}; margin-top: 2px; }}
.fb-node .i {{ font-size: 1.05rem; }}
.fb-node.good {{ border-color: rgba(16,185,129,.75); background: rgba(16,185,129,.10); box-shadow: 0 0 22px -8px {C['green']}; }}
.fb-node.bad {{ border-color: rgba(245,158,11,.6); background: rgba(245,158,11,.07); }}
.fb-arrow {{ flex: 0 0 26px; width: 26px; height: 2px; margin: 0 8px 0 4px; position: relative; }}
.fb-arrow.good {{ background: {C['green']}; }} .fb-arrow.bad {{ border-top: 2px dashed {C['amber']}; height: 0; }}
.fb-arrow::after {{ content: ''; position: absolute; right: -2px; top: -5px; border: 6px solid transparent; }}
.fb-arrow.good::after {{ border-left-color: {C['green']}; }} .fb-arrow.bad::after {{ top: -7px; border-left-color: {C['amber']}; }}
.fb-chain-title {{ font-size: .78rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
.fb-chips {{ display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; margin-top: 12px; }}
.fb-chip {{ padding: 5px 11px; border-radius: 999px; font-size: .78rem; background: rgba(255,255,255,.04);
    border: 1px solid rgba(255,255,255,.08); color: {C['text']}; }}

/* Check list (message precheck) */
.fb-check {{ display: flex; gap: 10px; align-items: flex-start; padding: 10px 12px; border-radius: 12px; margin-bottom: 8px;
    background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.06); }}
.fb-check .ok {{ color: {C['green']}; font-weight: 800; }} .fb-check .ko {{ color: {C['red']}; font-weight: 800; }}

.fb-footer {{ color: {C['muted']}; font-size: .74rem; border-top: 1px solid rgba(255,255,255,.06); margin-top: 34px; padding-top: 12px; }}
div[data-testid="stMetric"] {{ background: rgba(14,19,48,.7); border: 1px solid {C['border']}; border-radius: 14px; padding: 14px 16px; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
.stTabs [data-baseweb="tab"] {{ background: rgba(255,255,255,.03); border-radius: 10px 10px 0 0; padding: 8px 16px; }}
</style>
"""


def register_plotly_template():
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', colorway=COLORWAY,
        font=dict(family='Inter, Segoe UI, sans-serif', color=C['text'], size=12),
        title=dict(font=dict(size=14, color=C['text']), x=0, xanchor='left'),
        xaxis=dict(gridcolor='rgba(255,255,255,.06)', zerolinecolor='rgba(255,255,255,.12)', linecolor='rgba(255,255,255,.12)'),
        yaxis=dict(gridcolor='rgba(255,255,255,.06)', zerolinecolor='rgba(255,255,255,.12)', linecolor='rgba(255,255,255,.12)'),
        legend=dict(bgcolor='rgba(0,0,0,0)', font=dict(color=C['muted'])),
        hoverlabel=dict(bgcolor=C['panel2'], bordercolor=C['violet'], font=dict(color=C['text'])),
        margin=dict(l=10, r=10, t=36, b=10))
    pio.templates['flowbridge'] = t
    pio.templates.default = 'flowbridge'


def sparkline_svg(values, color=None, width=220, height=38, bars=True):
    """Tiny inline SVG chart built from the given numbers (no external assets)."""
    color = color or C['violet']
    vals = [float(v) for v in values]
    if not vals: return ''
    lo, hi = min(vals), max(vals); span = (hi - lo) or 1.0
    n = len(vals)
    if bars:
        w = width / n; parts = []
        for i, v in enumerate(vals):
            h = 4 + (v - lo) / span * (height - 4)
            parts.append(f'<rect x="{i*w+1:.1f}" y="{height-h:.1f}" width="{max(w-2,1):.1f}" height="{h:.1f}" rx="1.5" fill="{color}" opacity="{0.45+0.55*(i+1)/n:.2f}"/>')
        body = ''.join(parts)
    else:
        pts = ' '.join(f'{i*width/(n-1 if n>1 else 1):.1f},{height-2-(v-lo)/span*(height-6):.1f}' for i, v in enumerate(vals))
        body = (f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
                f'<polyline points="0,{height} {pts} {width},{height}" fill="{color}" opacity=".12" stroke="none"/>')
    return f'<svg class="fb-spark" width="100%" height="{height}" viewBox="0 0 {width} {height}" preserveAspectRatio="none">{body}</svg>'


def kpi_card(label, value, sub='', spark='', tone=None):
    tone_cls = {'up': 'fb-up', 'down': 'fb-down'}.get(tone, '')
    sub_html = f'<div class="fb-kpi-sub"><span class="{tone_cls}">{sub}</span></div>' if sub else ''
    return f'<div class="fb-card"><div class="fb-kpi-label">{escape(label)}</div><div class="fb-kpi-value">{value}</div>{sub_html}{spark}</div>'


def section(title, note=''):
    return f'<div class="fb-section"><h3>{escape(title)}</h3><span>{escape(note)}</span></div>'


def route_chain(steps, good=True, title='', chips=()):
    """steps: list of (title, subtitle). Renders the sending → intermediary → receiving diagram."""
    kind = 'good' if good else 'bad'
    color = C['green'] if good else C['amber']
    parts = []
    for i, (t, s) in enumerate(steps):
        if i: parts.append(f'<div class="fb-arrow {kind}"></div>')
        parts.append(f'<div class="fb-node {kind}"><div class="i">🏦</div><div class="t">{escape(t)}</div><div class="s">{escape(s)}</div></div>')
    head = f'<div class="fb-chain-title" style="color:{color}">{escape(title)}</div>' if title else ''
    chip_html = ''.join(f'<span class="fb-chip">{escape(c)}</span>' for c in chips)
    return (f'<div class="fb-card" style="text-align:center;margin-bottom:14px">{head}<div class="fb-chain">{"".join(parts)}</div>'
            f'<div class="fb-chips">{chip_html}</div></div>')


def check_row(ok, text):
    mark = '<span class="ok">✓</span>' if ok else '<span class="ko">✕</span>'
    return f'<div class="fb-check">{mark}<div>{escape(text)}</div></div>'
