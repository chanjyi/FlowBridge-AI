"""Plotly figures for the dashboard. Inputs are synthetic data / model outputs; nothing is fetched live."""
import numpy as np
import plotly.graph_objects as go
from .network import COUNTRIES
from .ui_theme import C

CITY = {'MY': 'Kuala Lumpur', 'SG': 'Singapore', 'TH': 'Bangkok', 'ID': 'Jakarta', 'PH': 'Manila',
        'IN': 'Mumbai', 'HK': 'Hong Kong', 'GB': 'London', 'DE': 'Frankfurt', 'US': 'New York',
        'AU': 'Sydney', 'JP': 'Tokyo'}
ROLE_LABEL = {'Endpoint': 'Fictional bank', 'Correspondent': 'Fictional correspondent hub'}


def _arc(lat1, lon1, lat2, lon2, n=28, lift=0.18):
    """Quadratic Bézier between two points with a perpendicular lift, for a curved 'flight path' look."""
    mx, my = (lon1 + lon2) / 2, (lat1 + lat2) / 2
    dx, dy = lon2 - lon1, lat2 - lat1
    cx, cy = mx - dy * lift, my + dx * lift
    t = np.linspace(0, 1, n)
    lon = (1 - t) ** 2 * lon1 + 2 * (1 - t) * t * cx + t ** 2 * lon2
    lat = (1 - t) ** 2 * lat1 + 2 * (1 - t) * t * cy + t ** 2 * lat2
    return list(lat), list(lon)


def _glow_lines(fig, segments, color, widths=(9, 4, 1.6), opacities=(.07, .18, .9), name=None, showlegend=False):
    lats, lons = [], []
    for la, lo in segments:
        lats += la + [None]; lons += lo + [None]
    for i, (w, o) in enumerate(zip(widths, opacities)):
        fig.add_trace(go.Scattergeo(lat=lats, lon=lons, mode='lines', line=dict(width=w, color=color), opacity=o,
                                    hoverinfo='skip', name=name, showlegend=showlegend and i == len(widths) - 1))


def _geo_layout(fig, height, scope_asia=False):
    fig.update_geos(projection_type='natural earth', bgcolor='rgba(0,0,0,0)', showland=True, landcolor='#141B45',
                    showocean=True, oceancolor='#070A1C', showcountries=True, countrycolor='rgba(139,92,246,.22)',
                    showcoastlines=True, coastlinecolor='rgba(139,92,246,.35)', showframe=False, showlakes=False,
                    lataxis=dict(showgrid=True, gridcolor='rgba(255,255,255,.035)', range=[-50, 72]),
                    lonaxis=dict(showgrid=True, gridcolor='rgba(255,255,255,.035)'))
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor='rgba(0,0,0,0)',
                      legend=dict(orientation='h', y=0.02, x=0.01, font=dict(color=C['muted'], size=11)),
                      dragmode=False)
    return fig


def network_map(g, df=None, height=520, labels=True):
    """Glowing corridor map. With df, arc brightness follows synthetic transaction volume."""
    fig = go.Figure()
    if df is not None and len(df):
        vol = df.groupby(['source', 'destination']).size()
        top = vol.sort_values(ascending=False)
        strong = top.head(len(top) // 3).index; rest = top.index[len(top) // 3:]
        for idx, color, w in [(rest, C['violet'], (6, 2.5, 1)), (strong, C['cyan'], (10, 4.5, 1.8))]:
            segs, seen = [], set()
            for a, b in idx:
                key = frozenset((a, b))
                if key in seen: continue  # draw each corridor pair once
                seen.add(key); segs.append(_arc(*COUNTRIES[a][2:], *COUNTRIES[b][2:]))
            _glow_lines(fig, segs, color, widths=w)
    else:
        segs = [_arc(g.nodes[a]['lat'], g.nodes[a]['lon'], g.nodes[b]['lat'], g.nodes[b]['lon'], lift=.12)
                for a, b in g.edges if a < b]
        _glow_lines(fig, segs, C['violet'], widths=(6, 2.5, 1), opacities=(.06, .15, .7), name='Fictional directed link', showlegend=True)
    _nodes(fig, g, labels=labels)
    return _geo_layout(fig, height)


def _nodes(fig, g, outage=None, labels=True, highlight=()):
    for role, color, size in [('Endpoint', C['violet_l'], 7), ('Correspondent', C['amber'], 9)]:
        ids = [n for n, d in g.nodes(data=True) if d['role'] == role and n != outage]
        lat = [g.nodes[n]['lat'] for n in ids]; lon = [g.nodes[n]['lon'] for n in ids]
        hover = [f"<b>{n}</b><br>{CITY[g.nodes[n]['country']]} · {ROLE_LABEL[role]}" for n in ids]
        fig.add_trace(go.Scattergeo(lat=lat, lon=lon, mode='markers', marker=dict(size=size * 3.2, color=color, opacity=.16),
                                    hoverinfo='skip', showlegend=False))
        fig.add_trace(go.Scattergeo(lat=lat, lon=lon, mode='markers+text' if labels and role == 'Endpoint' else 'markers',
                                    marker=dict(size=size, color=color, line=dict(width=1, color='white')),
                                    text=[CITY[g.nodes[n]['country']].upper() for n in ids] if labels and role == 'Endpoint' else None,
                                    textposition='top center', textfont=dict(size=9, color='rgba(232,234,248,.75)'),
                                    hovertext=hover, hovertemplate='%{hovertext}<extra></extra>', name=ROLE_LABEL[role]))


def route_map(g, path, outage=None, alt_path=None, height=430, animate=True, alt_name='Least-preferred eligible path'):
    """Selected route as a glowing arc chain with an optional animated pulse travelling along it."""
    fig = go.Figure()
    segs = [_arc(g.nodes[a]['lat'], g.nodes[a]['lon'], g.nodes[b]['lat'], g.nodes[b]['lon'], lift=.12)
            for a, b in g.edges if a < b]
    _glow_lines(fig, segs, C['violet'], widths=(3, 1), opacities=(.05, .22))
    if alt_path:
        alt = [_arc(g.nodes[a]['lat'], g.nodes[a]['lon'], g.nodes[b]['lat'], g.nodes[b]['lon'])
               for a, b in zip(alt_path, alt_path[1:])]
        lats, lons = [], []
        for la, lo in alt: lats += la + [None]; lons += lo + [None]
        fig.add_trace(go.Scattergeo(lat=lats, lon=lons, mode='lines', line=dict(width=2, color=C['amber'], dash='dash'),
                                    opacity=.8, hoverinfo='skip', name=alt_name))
    route = [_arc(g.nodes[a]['lat'], g.nodes[a]['lon'], g.nodes[b]['lat'], g.nodes[b]['lon']) for a, b in zip(path, path[1:])]
    _glow_lines(fig, route, C['green'], widths=(14, 6, 2.6), opacities=(.10, .25, 1), name='Recommended simulated path', showlegend=True)
    _nodes(fig, g, outage=outage, labels=True)
    if outage:
        fig.add_trace(go.Scattergeo(lat=[g.nodes[outage]['lat']], lon=[g.nodes[outage]['lon']], mode='markers',
                                    marker=dict(size=16, symbol='x', color=C['red'], line=dict(width=2, color=C['red'])),
                                    name=f'Unavailable: {outage}', hovertemplate=f'{outage} unavailable<extra></extra>'))
    _geo_layout(fig, height)
    if animate and route:
        lat = sum((la for la, _ in route), []); lon = sum((lo for _, lo in route), [])
        pulse = dict(mode='markers', marker=dict(size=13, color='white', line=dict(width=4, color=C['green'])),
                     hoverinfo='skip', showlegend=False)
        fig.add_trace(go.Scattergeo(lat=[lat[0]], lon=[lon[0]], **pulse))
        idx = len(fig.data) - 1
        fig.frames = [go.Frame(data=[go.Scattergeo(lat=[lat[i]], lon=[lon[i]], **pulse)], traces=[idx], name=str(i))
                      for i in range(0, len(lat), 2)]
        fig.update_layout(updatemenus=[dict(type='buttons', showactive=False, x=0.99, y=0.97, xanchor='right', yanchor='top',
                                            bgcolor=C['panel2'], bordercolor=C['violet'], font=dict(color=C['text']),
                                            buttons=[dict(label='▶ Animate payment', method='animate',
                                                          args=[None, dict(frame=dict(duration=45, redraw=True), fromcurrent=False,
                                                                           transition=dict(duration=0), mode='immediate')])])])
    return fig


def flow_sankey(df, top_n=12, height=430):
    """Synthetic transaction flows: sending market → first correspondent → receiving market."""
    d = df.copy()
    hops = d.route.str.split(' > ')
    d['via'] = [p[1] if len(p) > 2 else 'Direct bilateral' for p in hops]
    keep = d.groupby(['source', 'destination']).size().nlargest(60).index
    d = d.set_index(['source', 'destination']).loc[keep].reset_index()
    top_src = d.source.value_counts().head(top_n).index; top_dst = d.destination.value_counts().head(top_n).index
    d['src'] = np.where(d.source.isin(top_src), d.source.map(lambda c: COUNTRIES[c][0]), 'Other markets')
    d['dst'] = np.where(d.destination.isin(top_dst), d.destination.map(lambda c: COUNTRIES[c][0]), 'Other markets ')
    d['via_l'] = d.via.map(lambda v: v if v == 'Direct bilateral' else f'{v} hub')
    labels = list(dict.fromkeys(['S:' + x for x in d.src] + ['V:' + x for x in d.via_l] + ['D:' + x for x in d.dst]))
    ix = {k: i for i, k in enumerate(labels)}
    l1 = d.groupby(['src', 'via_l']).agg(n=('transaction_id', 'size'), dr=('delayed', 'mean')).reset_index()
    l2 = d.groupby(['via_l', 'dst']).agg(n=('transaction_id', 'size'), dr=('delayed', 'mean')).reset_index()
    src = [ix['S:' + a] for a in l1.src] + [ix['V:' + a] for a in l2.via_l]
    tgt = [ix['V:' + b] for b in l1.via_l] + [ix['D:' + b] for b in l2.dst]
    val = list(l1.n) + list(l2.n); dr = list(l1.dr) + list(l2.dr)
    link_col = [f'rgba(244,63,94,{.18+.45*max(0,r-.5)})' if r > .72 else f'rgba(139,92,246,{.22+.3*(1-r)})' for r in dr]
    node_col = [C['violet'] if k.startswith('S:') else C['amber'] if k.startswith('V:') else C['cyan'] for k in labels]
    fig = go.Figure(go.Sankey(arrangement='snap',
        node=dict(label=[k[2:].strip() for k in labels], color=node_col, pad=14, thickness=14, line=dict(width=0),
                  hovertemplate='%{label}<br>%{value:,} synthetic transfers<extra></extra>'),
        link=dict(source=src, target=tgt, value=val, color=link_col, customdata=[f'{r:.0%}' for r in dr],
                  hovertemplate='%{source.label} → %{target.label}<br>%{value:,} transfers · delay rate %{customdata}<extra></extra>')))
    fig.update_layout(height=height, margin=dict(l=4, r=4, t=8, b=8), font=dict(size=11, color=C['text']))
    return fig


def tradeoff_scatter(ranked, height=380):
    d = ranked.copy(); d['rank'] = np.arange(1, len(d) + 1)
    d['label'] = d.route.str.replace(' > ', ' → ')
    fig = go.Figure()
    for eff, color, name in [(False, 'rgba(141,148,184,.55)', 'Dominated'), (True, C['violet'], 'Pareto efficient')]:
        s = d[d.pareto_efficient == eff]
        fig.add_trace(go.Scatter(x=s.predicted_minutes, y=s.predicted_fee_myr, mode='markers', name=name,
            marker=dict(size=10 + 40 * s.delay_probability, color=color, line=dict(width=1, color='rgba(255,255,255,.5)'), opacity=.85),
            customdata=np.stack([s.label, s.delay_probability * 100, s['rank']], axis=-1) if len(s) else None,
            hovertemplate='#%{customdata[2]} %{customdata[0]}<br>ETA %{x:.0f} min · Fee RM %{y:.2f}<br>Delay risk %{customdata[1]:.1f}%<extra></extra>'))
    b = d.iloc[0]
    fig.add_trace(go.Scatter(x=[b.predicted_minutes], y=[b.predicted_fee_myr], mode='markers', name='Recommended',
                             marker=dict(symbol='star', size=22, color=C['green'], line=dict(width=1.5, color='white')),
                             hovertemplate='Recommended<br>%{x:.0f} min · RM %{y:.2f}<extra></extra>'))
    fig.update_layout(height=height, xaxis_title='Predicted duration (min)', yaxis_title='Predicted fee (MYR eq.)',
                      legend=dict(orientation='h', y=1.08, x=0))
    return fig


def daily_series(df, col='amount_myr', how='sum', days=14):
    s = df.set_index('timestamp_utc')[col].resample('D').agg(how)
    return s.tail(days)


# ------------------------------------------------------------------ Phase 2–4 figures
SERIES = [C['green'], C['violet'], C['amber'], C['cyan'], C['blue']]


def interval_chart(ranked, height=320):
    """ETA point prediction with conformal P10–P90 interval for each candidate route."""
    d = ranked.head(10).iloc[::-1]
    labels = [f"#{len(ranked.head(10)) - i} " + r.replace(' > ', '→') for i, r in enumerate(d.route)]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.r_[d.minutes_p10, d.minutes_p90], y=labels * 2, mode='markers', marker=dict(size=1, opacity=0),
                             hoverinfo='skip', showlegend=False))
    for lo, hi, y, best in zip(d.minutes_p10, d.minutes_p90, labels, [False] * (len(d) - 1) + [True]):
        fig.add_shape(type='line', x0=lo, x1=hi, y0=y, y1=y, line=dict(color=C['green'] if best else 'rgba(139,92,246,.7)', width=8))
    fig.add_trace(go.Scatter(x=d.predicted_minutes, y=labels, mode='markers', name='Point prediction',
                             marker=dict(size=11, color='white', line=dict(width=2, color=C['violet'])),
                             customdata=np.stack([d.minutes_p10, d.minutes_p90], -1),
                             hovertemplate='%{y}<br>%{x:.0f} min (80%% interval %{customdata[0]:.0f}–%{customdata[1]:.0f})<extra></extra>'))
    fig.update_layout(height=height, xaxis_title='Predicted duration (min) · bar = 80% conformal interval', yaxis_title=None, showlegend=False,
                      margin=dict(l=10, r=10, t=10, b=10))
    return fig


def ecdf_chart(sims, deadline, height=380, colors=None, log_x=False):
    """Probability of arrival within t minutes for each simulated route (Monte Carlo)."""
    fig = go.Figure(); colors = colors or SERIES
    for i, (name, tot) in enumerate(sims.items()):
        x = np.sort(np.asarray(tot)) / 60; y = np.arange(1, len(x) + 1) / len(x)
        step = max(1, len(x) // 400)
        fig.add_trace(go.Scatter(x=x[::step], y=y[::step], mode='lines', name=name, line=dict(width=3 if i == 0 else 2, color=colors[i % len(colors)]),
                                 hovertemplate='%{y:.0%} arrive within %{x:.1f} h<extra>' + name + '</extra>'))
    fig.add_vline(x=deadline / 60, line=dict(color=C['amber'], dash='dash'), annotation_text=f'deadline {deadline / 60:.0f} h',
                  annotation_font_color=C['amber'])
    fig.update_layout(height=height, xaxis_title='Hours after initiation (simulated)' + (' · log scale' if log_x else ''),
                      yaxis_title='Share of simulated payments arrived', yaxis_tickformat='.0%', legend=dict(orientation='h', y=1.12, x=0))
    if log_x: fig.update_xaxes(type='log')
    return fig


def components_chart(summaries, height=300):
    comp = ['message_repair', 'window_wait', 'queue', 'processing', 'exception', 'liquidity_hold']
    colors = [C['red'], C['amber'], C['blue'], C['violet'], '#E879F9', C['cyan']]
    fig = go.Figure()
    names = list(summaries)
    for c, col in zip(comp, colors):
        fig.add_trace(go.Bar(y=names, x=[summaries[n]['mean_components'][c] / 60 for n in names], name=c.replace('_', ' '),
                             orientation='h', marker_color=col, hovertemplate='%{y}: %{x:.1f} h<extra>' + c.replace('_', ' ') + '</extra>'))
    fig.update_layout(barmode='stack', height=height, xaxis_title='Mean hours by component', legend=dict(orientation='h', y=1.18, x=0))
    return fig


def window_heatmap(table, height=520):
    """Open (1) / closed (0) by UTC hour on a weekday for each institution."""
    from .settlement import WINDOWS
    z, labels = [], []
    for r in table.itertuples():
        o, c = WINDOWS[r.role]; off = r.utc_offset
        local = (np.arange(24) + 0.5 + off) % 24
        z.append(((local >= o) & (local < c)).astype(int)); labels.append(f'{r.institution} · {r.market}')
    fig = go.Figure(go.Heatmap(z=z, x=[f'{h:02d}' for h in range(24)], y=labels, colorscale=[[0, '#141B45'], [1, C['green']]],
                               showscale=False, xgap=2, ygap=2, hovertemplate='%{y}<br>%{x}:00 UTC: %{z}<extra>1 = open</extra>'))
    fig.update_layout(height=height, xaxis_title='Hour (UTC) on a weekday', yaxis=dict(autorange='reversed'), margin=dict(l=10, r=10, t=10, b=10))
    return fig


def stress_map(g, bott, failed=(), height=440):
    fig = go.Figure()
    base = [_arc(g.nodes[a]['lat'], g.nodes[a]['lon'], g.nodes[b]['lat'], g.nodes[b]['lon'], lift=.12) for a, b in g.edges if a < b]
    _glow_lines(fig, base, C['violet'], widths=(2,), opacities=(.12,))
    if len(bott):
        for lo, hi, color, name in [(0, 40, C['cyan'], 'Low stress'), (40, 75, C['amber'], 'Medium stress'), (75, 101, C['red'], 'High stress')]:
            sub = bott[(bott.stress_index >= lo) & (bott.stress_index < hi)]
            segs = [_arc(g.nodes[a]['lat'], g.nodes[a]['lon'], g.nodes[b]['lat'], g.nodes[b]['lon'], lift=.12) for a, b in zip(sub['from'], sub['to'])]
            if segs: _glow_lines(fig, segs, color, widths=(8, 2.4), opacities=(.12, .95), name=name, showlegend=True)
    _nodes(fig, g, labels=True)
    if failed:
        fig.add_trace(go.Scattergeo(lat=[g.nodes[f]['lat'] for f in failed], lon=[g.nodes[f]['lon'] for f in failed], mode='markers',
                                    name='Failed hub', text=list(failed), hovertemplate='%{text} failed<extra></extra>',
                                    marker=dict(size=16, symbol='x', color=C['red'], line=dict(width=2, color=C['red']))))
    return _geo_layout(fig, height)


def cascade_chart(result, height=300):
    r = result['rounds']
    fig = go.Figure(go.Bar(x=[f"Round {x['round']}" for x in r], y=[x['unserved_share'] for x in r], marker_color=C['red'],
                           text=[f"{x['unserved_share']:.0%} · failed: {', '.join(x['failed_hubs'])}" for x in r], textposition='outside',
                           hovertemplate='%{x}: %{y:.1%} of demand unserved<extra></extra>'))
    fig.update_layout(height=height, yaxis_tickformat='.0%', yaxis_title='Demand with no eligible route', yaxis_range=[0, 1.15])
    return fig


def model_comparison_chart(comp, height=340):
    d = comp.sort_values('duration_mae', ascending=False)
    colors = ['rgba(141,148,184,.55)' if 'baseline' in m else C['violet'] for m in d.model]
    fig = go.Figure(go.Bar(x=d.duration_mae, y=d.model, orientation='h', marker_color=colors, text=[f'{v:.1f}' for v in d.duration_mae],
                           textposition='outside', hovertemplate='%{y}: MAE %{x:.2f} min<extra></extra>'))
    fig.update_layout(height=height, xaxis_title='Duration MAE on chronological holdout (min, lower is better)',
                      xaxis_range=[0, d.duration_mae.max() * 1.15])
    return fig


def rolling_chart(roll, height=330):
    fig = go.Figure()
    for col, name, color in [('rf_duration_mae', 'Random forest', C['violet']), ('heuristic_duration_mae', 'Route heuristic', C['amber']),
                             ('median_duration_mae', 'Train median', C['muted'])]:
        fig.add_trace(go.Scatter(x=roll.test_start, y=roll[col], mode='lines+markers', name=name, line=dict(color=color, width=3)))
    fig.update_layout(height=height, xaxis_title='Test block start (expanding training window)', yaxis_title='Duration MAE (min)',
                      legend=dict(orientation='h', y=1.12, x=0), yaxis_rangemode='tozero')
    return fig


def reliability_compare(raw, cal, height=380):
    fig = go.Figure([go.Scatter(x=[0, 1], y=[0, 1], mode='lines', line=dict(color=C['muted'], dash='dot'), name='Perfect calibration'),
                     go.Scatter(x=raw['mean_predicted'], y=raw['observed_rate'], mode='lines+markers', name='Raw random forest',
                                line=dict(color=C['amber'], width=2), marker=dict(size=7)),
                     go.Scatter(x=cal['mean_predicted'], y=cal['observed_rate'], mode='lines+markers', name='Platt-calibrated (used in app)',
                                line=dict(color=C['cyan'], width=3), marker=dict(size=9))])
    fig.update_layout(height=height, xaxis_title='Mean predicted delay probability', yaxis_title='Observed delay rate (holdout)',
                      xaxis_range=[0, 1], yaxis_range=[0, 1.02], legend=dict(orientation='h', y=1.12, x=0))
    return fig


def anomaly_scatter(scored, height=400):
    d = scored.copy()
    d['group'] = np.where(d.injected != '', 'Injected: ' + d.injected, np.where(d.flagged, 'Flagged (no injection)', 'Normal'))
    fig = go.Figure()
    palette = {'Normal': 'rgba(141,148,184,.35)', 'Flagged (no injection)': C['amber'], 'Injected: fee_spike': C['red'],
               'Injected: stalled_payment': '#E879F9', 'Injected: unusual_size': C['cyan']}
    for grp, color in palette.items():
        s = d[d.group == grp]
        if s.empty: continue
        sym = np.where(s.flagged, 'circle', 'circle-open')
        fig.add_trace(go.Scatter(x=s.duration_minutes / s.base_minutes, y=s.fee_myr - s.base_fee_myr, mode='markers', name=grp,
                                 marker=dict(size=6 if grp == 'Normal' else 10, color=color, symbol=sym, line=dict(width=1.5, color=color)),
                                 customdata=np.stack([s.transaction_id, s.anomaly_score, s.flagged], -1),
                                 hovertemplate='%{customdata[0]}<br>score %{customdata[1]:.2f} · flagged %{customdata[2]}<extra>' + grp + '</extra>'))
    fig.update_layout(height=height, xaxis_title='Duration ÷ route base minutes', yaxis_title='Fee minus route base fee (RM)',
                      xaxis_type='log', legend=dict(orientation='h', y=1.14, x=0))
    return fig


# ------------------------------------------------------------------ Phase 5–6 figures
def benchmark_chart(bt, height=640):
    """Dumbbell: World Bank RPW corridor average (real) vs FlowBridge simulated fee (synthetic), with G20 lines."""
    d = bt.sort_values('rpw_cost_pct')
    fig = go.Figure()
    for _, r in d.iterrows():
        fig.add_shape(type='line', x0=r.simulated_fee_pct, x1=r.rpw_cost_pct, y0=r.corridor, y1=r.corridor,
                      line=dict(color='rgba(141,148,184,.35)', width=2))
    fig.add_trace(go.Scatter(x=d.simulated_fee_pct, y=d.corridor, mode='markers', name='FlowBridge simulated fee (synthetic, no FX margin)',
                             marker=dict(size=10, color=C['violet'], symbol='diamond'),
                             hovertemplate='%{y}: %{x:.2f}% simulated<extra></extra>'))
    fig.add_trace(go.Scatter(x=d.rpw_cost_pct, y=d.corridor, mode='markers', name='World Bank RPW average total cost, USD 200 (real, Q3 2025)',
                             marker=dict(size=12, color=[C['red'] if v > 5 else C['amber'] if v > 3 else C['green'] for v in d.rpw_cost_pct],
                                         line=dict(width=1, color='white')),
                             hovertemplate='%{y}: %{x:.2f}% (World Bank RPW)<extra></extra>'))
    # Threshold lines are explained in the legend (dashed entries), so no label overlaps the points or axis ticks.
    for x, label, color in [(3, 'G20 remittance average target (3%)', C['green']), (5, 'G20 no corridor above (5%)', C['red'])]:
        fig.add_vline(x=x, line=dict(color=color, dash='dash', width=1.5))
        fig.add_trace(go.Scatter(x=[None], y=[None], mode='lines', name=label, line=dict(color=color, dash='dash', width=1.5), hoverinfo='skip'))
    fig.update_layout(height=height, xaxis_title='Cost as % of amount sent', yaxis_title=None, legend=dict(orientation='h', y=1.06, x=0),
                      margin=dict(l=10, r=10, t=50, b=40))
    return fig


def target_bullets(rows, height=330):
    """rows: list of dicts(label, target, real, simulated, unit, lower_is_better). One horizontal bullet per KPI."""
    fig = go.Figure()
    labels = [r['label'] for r in rows]
    fig.add_trace(go.Bar(y=labels, x=[r['real'] for r in rows], orientation='h', name='Latest real-world KPI',
                         marker_color='rgba(96,165,250,.55)', text=[f"{r['real']:.1f}{r['unit']}" for r in rows], textposition='inside',
                         hovertemplate='%{y}: %{x:.1f}<extra>latest real KPI</extra>'))
    fig.add_trace(go.Scatter(y=labels, x=[r['simulated'] for r in rows], mode='markers', name='FlowBridge simulation (synthetic)',
                             marker=dict(symbol='diamond', size=13, color=C['violet'], line=dict(width=1, color='white')),
                             hovertemplate='%{y}: %{x:.1f}<extra>simulation</extra>'))
    fig.add_trace(go.Scatter(y=labels, x=[r['target'] for r in rows], mode='markers', name='G20 target',
                             marker=dict(symbol='line-ns', size=26, line=dict(width=4, color=C['green'])),
                             hovertemplate='%{y}: target %{x}<extra></extra>'))
    fig.update_layout(height=height, barmode='overlay', legend=dict(orientation='h', y=1.15, x=0), xaxis_title='Value (see unit in label)',
                      yaxis=dict(autorange='reversed'), margin=dict(l=10, r=10, t=40, b=10))
    return fig


def nexus_timeline_html(events):
    from html import escape
    items = ''.join(f'''<div style="flex:1;min-width:150px;position:relative;padding:14px 12px 0">
        <div style="width:12px;height:12px;border-radius:50%;background:{c};box-shadow:0 0 12px {c};margin-bottom:10px"></div>
        <div style="font-weight:800;color:{C['text']};font-size:.95rem">{escape(when)}</div>
        <div style="color:{C['muted']};font-size:.8rem;line-height:1.4;margin-top:4px">{escape(what)}</div></div>'''
                    for when, what, c in events)
    return f'''<div class="fb-card" style="padding:12px 16px"><div style="display:flex;gap:6px;flex-wrap:wrap;
        background:linear-gradient(90deg,{C['violet']}33,{C['green']}33) 0 20px/100% 2px no-repeat">{items}</div></div>'''
