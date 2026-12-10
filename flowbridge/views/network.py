"""Network intelligence page: link map, route-aware centrality, outage impact."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from ..network import COUNTRIES, HUBS
from .. import charts
from ..ui_theme import C, kpi_card, section
from .common import plot, html, fmt_country, page_header, footer, network_stats


def render(ctx):
    g = ctx.g
    page_header('Network intelligence', 'Fictional institutions, directed correspondent links and resilience of the simulated graph.')
    from .workflow import payment
    from ..network import eligible_routes
    p=payment(); paths=eligible_routes(g,p['source'],p['dest'])
    st.info(f"Current case {p['source']} → {p['dest']}: {len(paths)} topological paths. "
            'Compare them in Route optimizer, where amount-specific liquidity constraints are also applied.')
    cent, impact, diversity = network_stats()
    k = st.columns(4)
    k[0].markdown(kpi_card('Fictional institutions', f'{g.number_of_nodes()}', f'{len(COUNTRIES)} banks · {len(HUBS)} correspondent hubs'), unsafe_allow_html=True)
    k[1].markdown(kpi_card('Directed links', f'{g.number_of_edges()}', 'one-way relationships'), unsafe_allow_html=True)
    k[2].markdown(kpi_card('Eligible paths / corridor', f'{np.mean(diversity):.1f}', f'min {min(diversity)} · max {max(diversity)} (≤3 hops)'), unsafe_allow_html=True)
    k[3].markdown(kpi_card('Single points of failure', f'{int((impact.corridors_disconnected>0).sum())}', 'hubs whose loss disconnects a corridor'), unsafe_allow_html=True)
    plot(charts.network_map(g, height=470), key='net_map')
    l, r = st.columns(2)
    with l:
        html(section('Route-aware centrality', 'share of corridors whose fastest eligible route uses the hub'))
        cd = pd.DataFrame({'node': list(cent), 'share': list(cent.values())})
        cd = cd[cd.node.map(lambda x: g.nodes[x]['role'] == 'Correspondent')].sort_values('share')
        fig = go.Figure(go.Bar(x=cd.share, y=cd.node, orientation='h', marker_color=C['violet'], text=[f'{v:.0%}' for v in cd.share],
                               textposition='outside', hovertemplate='%{y}: %{x:.1%} of corridors<extra></extra>'))
        fig.update_layout(height=300, xaxis_tickformat='.0%', xaxis_range=[0, max(cd.share) * 1.25])
        plot(fig, key='cent')
        st.caption('Respects routing rules (endpoints never intermediate). Plain graph betweenness was replaced because it counted bank endpoints as intermediaries.')
    with r:
        html(section('Hub outage impact', 'loss of eligible-path diversity'))
        im = impact.assign(loss=impact.path_diversity_loss).sort_values('loss')
        fig = go.Figure(go.Bar(x=im.loss, y=im.node, orientation='h', marker_color=C['amber'], text=[f'−{v:.0%}' for v in im.loss], textposition='outside',
                               customdata=np.stack([im.eligible_paths_before, im.eligible_paths_after, im.corridors_disconnected], -1),
                               hovertemplate='%{y} unavailable<br>paths %{customdata[0]} → %{customdata[1]}<br>corridors disconnected: %{customdata[2]}<extra></extra>'))
        fig.update_layout(height=300, xaxis_tickformat='.0%', xaxis_range=[0, max(im.loss) * 1.25])
        plot(fig, key='impact')
        st.caption('Deterministic single-node removal on the fictional graph — not a Monte Carlo or operational resilience assessment.')
    with st.expander('Institution table'):
        table = pd.DataFrame([{'institution': nd, 'market': fmt_country(a['country']), 'role': a['role'], 'incoming_links': g.in_degree(nd),
                               'outgoing_links': g.out_degree(nd), 'route_centrality': cent[nd]} for nd, a in g.nodes(data=True)]).sort_values('route_centrality', ascending=False)
        st.dataframe(table, hide_index=True, width='stretch', column_config={
            'route_centrality': st.column_config.ProgressColumn('Route centrality', min_value=0., max_value=1., format='percent')})
    st.caption('Centrality and outage impact describe the simulated graph only. They do not establish actual systemic importance.')
    footer()

