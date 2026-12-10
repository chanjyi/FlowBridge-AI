"""Fictional correspondent network. No bank, fee or corridor is a live quote."""
from dataclasses import dataclass
from itertools import pairwise
import networkx as nx

COUNTRIES = {
    'MY': ('Malaysia', 'MYR', 3.14, 101.69), 'SG': ('Singapore', 'SGD', 1.35, 103.82),
    'TH': ('Thailand', 'THB', 13.75, 100.50), 'ID': ('Indonesia', 'IDR', -6.21, 106.85),
    'PH': ('Philippines', 'PHP', 14.60, 120.98), 'IN': ('India', 'INR', 19.08, 72.88),
    'HK': ('Hong Kong', 'HKD', 22.32, 114.17), 'GB': ('United Kingdom', 'GBP', 51.50, -0.12),
    'DE': ('Germany', 'EUR', 50.11, 8.68), 'US': ('United States', 'USD', 40.71, -74.01),
    'AU': ('Australia', 'AUD', -33.87, 151.21), 'JP': ('Japan', 'JPY', 35.68, 139.69),
}
# Fictional endpoint per market; hub IDs are separate fictional institutions.
HUBS = ('SG', 'HK', 'GB', 'US')

def endpoint(country): return f'{country}-E'
def hub(country): return f'{country}-H'

def build_network():
    g = nx.DiGraph()
    for code, (name, currency, lat, lon) in COUNTRIES.items():
        g.add_node(endpoint(code), country=code, currency=currency, lat=lat, lon=lon, role='Endpoint')
        if code in HUBS:
            g.add_node(hub(code), country=code, currency=currency, lat=lat+0.2, lon=lon+0.2, role='Correspondent')
    # Regional and inter-hub connections intentionally differ; directed edges only.
    connections = {'MY':['SG','HK','GB'], 'SG':['SG','HK','US'], 'TH':['SG','HK'],
        'ID':['SG','HK'], 'PH':['SG','HK','US'], 'IN':['SG','GB'], 'HK':['HK','SG','US'],
        'GB':['GB','US','SG'], 'DE':['GB','US','SG'], 'US':['US','GB','HK'],
        'AU':['SG','HK','US'], 'JP':['HK','SG','US']}
    def add(a,b):
        ca,cb=g.nodes[a]['country'],g.nodes[b]['country']
        # Fixed deterministic fictional attributes, not calibrated to actual bank data.
        k=sum(ord(x) for x in a+'>'+b)
        local=ca==cb
        g.add_edge(a,b, base_minutes=12+k%16 if local else 25+k%55,
                   fee_myr=1+k%3 if local else 3+k%9,
                   reliability=0.965+(k%31)/1000,
                   capacity=100+k%130)
    for code, hs in connections.items():
        for h in hs: add(endpoint(code),hub(h)); add(hub(h),endpoint(code))
    for a in HUBS:
        for b in HUBS:
            if a!=b: add(hub(a),hub(b))
    # A few hypothetical direct bilateral corridors.
    for a,b in [('MY','SG'),('MY','TH'),('SG','ID'),('SG','PH'),('GB','DE'),('US','GB'),('HK','JP')]:
        add(endpoint(a),endpoint(b)); add(endpoint(b),endpoint(a))
    return g

@dataclass(frozen=True)
class Scenario:
    load: float = 1.0
    outage: str | None = None
    fee_multiplier: float = 1.0
    def __post_init__(self):
        if not 0.5 <= self.load <= 3: raise ValueError('Load must be 0.5–3.0')
        if not 0.5 <= self.fee_multiplier <= 3: raise ValueError('Fee multiplier must be 0.5–3.0')

def eligible_routes(g, source, destination, scenario=Scenario(), max_hops=3):
    if not isinstance(max_hops, int) or not 1 <= max_hops <= 3:
        raise ValueError('Maximum hops must be an integer from 1 to 3')
    if source==destination or source not in COUNTRIES or destination not in COUNTRIES: return []
    if scenario.outage is not None and scenario.outage not in g: raise ValueError('Unknown outage node')
    a,b=endpoint(source),endpoint(destination)
    if scenario.outage in (a,b) or a not in g or b not in g: return []
    work=g.copy()
    if scenario.outage: work.remove_node(scenario.outage)
    # Endpoints may only originate or terminate a transfer, never act as intermediaries.
    work.remove_nodes_from([n for n,d in work.nodes(data=True) if d.get('role')!='Correspondent' and n not in (a,b)])
    return sorted(nx.all_simple_paths(work,a,b,cutoff=max_hops), key=lambda p:(len(p),p))

def route_attributes(g, path, scenario=Scenario()):
    edges=[g[a][b] for a,b in pairwise(path)]
    if not edges: raise ValueError('Route must contain an edge')
    reliability=1.0
    for e in edges: reliability*=e['reliability']
    return {'hops':len(edges), 'base_minutes':sum(e['base_minutes'] for e in edges),
            'base_fee_myr':sum(e['fee_myr'] for e in edges)*scenario.fee_multiplier,
            'route_reliability':reliability, 'min_capacity':min(e['capacity'] for e in edges),
            'load':scenario.load}


def best_route(g, source, destination, scenario=Scenario()):
    """Lowest fictional base-minutes eligible route, or None when no route exists."""
    paths=eligible_routes(g,source,destination,scenario)
    if not paths: return None
    return min(paths,key=lambda p:(route_attributes(g,p,scenario)['base_minutes'],len(p),p))


def route_centrality(g, scenario=Scenario()):
    """Share of directed corridors whose fastest *eligible* route uses each node as an intermediary.

    Unlike plain graph betweenness, this respects the routing rules: endpoints can never be
    intermediaries and unavailable nodes are excluded. Describes the fictional graph only.
    """
    counts={n:0 for n in g.nodes}; corridors=0
    for a in COUNTRIES:
        for b in COUNTRIES:
            if a==b: continue
            p=best_route(g,a,b,scenario)
            if p is None: continue
            corridors+=1
            for node in p[1:-1]: counts[node]+=1
    return {n:(c/corridors if corridors else 0.0) for n,c in counts.items()}


def outage_impact(g, node):
    """Effect of removing one node: corridors losing every route and change in path diversity."""
    if node not in g: raise ValueError('Unknown node')
    lost=[]; before=after=0
    for a in COUNTRIES:
        for b in COUNTRIES:
            if a==b: continue
            n0=len(eligible_routes(g,a,b)); n1=len(eligible_routes(g,a,b,Scenario(outage=node)))
            before+=n0; after+=n1
            if n0 and not n1: lost.append(f'{a}→{b}')
    return {'node':node,'corridors_disconnected':len(lost),'disconnected':lost,
            'eligible_paths_before':before,'eligible_paths_after':after,
            'path_diversity_loss':1-after/before if before else 0.0}
