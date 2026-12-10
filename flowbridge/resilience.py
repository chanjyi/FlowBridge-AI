"""Phase 3 network resilience on the fictional graph: traffic assignment, bottlenecks, cascading failure
and Monte Carlo route simulation.

This is a mechanistic, assumption-driven simulator, separate from the ML models (which learn from the synthetic
generator). Every distribution and parameter is documented here and is illustrative only.
"""
from dataclasses import dataclass
from itertools import pairwise
import numpy as np
import pandas as pd
from .network import eligible_routes, route_attributes
from .settlement import UTC_OFFSET_HOURS, institution_window, wait_until_open, to_clock, liquidity_issues


# ------------------------------------------------------------------ traffic assignment & bottlenecks
def corridor_demand(df):
    """Average synthetic transfers per day for each directed corridor."""
    days = max(1.0, (df.timestamp_utc.max() - df.timestamp_utc.min()).total_seconds() / 86400)
    return (df.groupby(['source', 'destination']).size() / days).to_dict()


def _without(g, failed):
    work = g.copy(); work.remove_nodes_from([n for n in failed if n in work]); return work


def _fastest(work, a, b):
    if f'{a}-E' not in work or f'{b}-E' not in work: return None
    paths = eligible_routes(work, a, b)
    return min(paths, key=lambda p: (route_attributes(work, p)['base_minutes'], len(p), p)) if paths else None


def assign_traffic(g, demand, failed=()):
    """All-or-nothing assignment of each corridor's demand to its fastest eligible route."""
    work = _without(g, failed)
    node_load = {n: 0.0 for n in work.nodes}; edge_flow = {e: 0.0 for e in work.edges}
    unserved, routes = 0.0, {}
    for (a, b), v in demand.items():
        p = _fastest(work, a, b); routes[(a, b)] = p
        if p is None: unserved += v; continue
        for n in p[1:-1]: node_load[n] += v
        for e in pairwise(p): edge_flow[e] += v
    return node_load, edge_flow, unserved, routes


def bottlenecks(g, demand, failed=()):
    """Relative stress per link: assigned flow / fictional capacity index, rescaled so the busiest link = 100.

    Synthetic record counts are a sample, so absolute utilisation would be meaningless; the index ranks links only.
    """
    _, flow, unserved, _ = assign_traffic(g, demand, failed)
    total = sum(demand.values()) or 1.0
    rows = [{'link': f'{a} → {b}', 'from': a, 'to': b, 'flow_share': v / total, 'capacity_index': g[a][b]['capacity'],
             'ratio': v / g[a][b]['capacity']} for (a, b), v in flow.items() if v > 0]
    out = pd.DataFrame(rows)
    if out.empty: return out
    out['stress_index'] = out.ratio / out.ratio.max() * 100
    out.attrs['unserved_share'] = unserved / total
    return out.drop(columns='ratio').sort_values('stress_index', ascending=False).reset_index(drop=True)


def cascade(g, demand, initial_failures, alpha=0.3, max_rounds=10):
    """Motter–Lai style overload cascade on correspondent hubs.

    Each hub's capacity = (1 + alpha) × its baseline load. After the initial failure, traffic is reassigned;
    any hub whose new load exceeds capacity fails in the next round. Repeats until stable.
    """
    if not isinstance(max_rounds,int) or not 1<=max_rounds<=100 or not np.isfinite(alpha) or alpha<0:
        raise ValueError('Use 1–100 cascade rounds and a finite nonnegative capacity margin')
    if any(n not in g or g.nodes[n]['role']!='Correspondent' for n in initial_failures):
        raise ValueError('Initial failures must identify existing correspondent hubs')
    if any(not np.isfinite(v) or v<0 for v in demand.values()): raise ValueError('Demand must be finite and nonnegative')
    base_load, _, base_unserved, _ = assign_traffic(g, demand)
    hubs = [n for n, d in g.nodes(data=True) if d['role'] == 'Correspondent']
    cap = {h: (1 + alpha) * base_load[h] for h in hubs}
    total = sum(demand.values()); failed = list(initial_failures); rounds = []
    for r in range(max_rounds):
        load, _, unserved, routes = assign_traffic(g, demand, failed)
        new = [h for h in hubs if h not in failed and load.get(h, 0) > cap[h] + 1e-9]
        rounds.append({'round': r, 'failed_hubs': list(failed), 'newly_overloaded': new,
                       'unserved_share': unserved / total if total else 0.0,
                       'disconnected_corridors': sum(1 for p in routes.values() if p is None),
                       'loads': {h: load.get(h, 0.0) for h in hubs if h not in failed}})
        if not new: break
        failed += new
    converged=not rounds[-1]['newly_overloaded']
    if not converged:
        load,_,unserved,routes=assign_traffic(g,demand,failed)
        rounds.append({'round':len(rounds),'failed_hubs':list(failed),'newly_overloaded':[],
                       'unserved_share':unserved/total if total else 0.0,
                       'disconnected_corridors':sum(p is None for p in routes.values()),
                       'loads':{h:load.get(h,0.0) for h in hubs if h not in failed}})
    return {'alpha': alpha, 'capacity': cap, 'baseline_load': {h: base_load[h] for h in hubs},
            'rounds': rounds, 'final_failed': failed, 'final_unserved_share': rounds[-1]['unserved_share'],
            'baseline_unserved_share': base_unserved / total if total else 0.0,'converged':converged}


# ------------------------------------------------------------------ Monte Carlo
@dataclass(frozen=True)
class MCAssumptions:
    """Illustrative distributions. Change them and the results change — that is the point of a what-if tool."""
    processing_sigma: float = 0.35        # lognormal shape around each link's base minutes
    utilisation_at_load_1: float = 0.55   # queue utilisation ρ at load 1.0 for a link with capacity 130
    max_rho: float = 0.95
    exception_mean_minutes: float = 90.0  # gamma(2, mean/2) investigation time when a link 'fails'
    message_repair_minutes: float = 60.0  # exponential mean repair time for a defective message
    liquidity_hold: tuple = (60.0, 240.0)  # uniform hold when amount exceeds a fictional limit
    respect_windows: bool = True

    def __post_init__(self):
        vals=(self.processing_sigma,self.utilisation_at_load_1,self.max_rho,self.exception_mean_minutes,self.message_repair_minutes,*self.liquidity_hold)
        if not all(np.isfinite(v) and v>=0 for v in vals) or not 0<self.max_rho<1 or self.liquidity_hold[0]>self.liquidity_hold[1]:
            raise ValueError('Invalid Monte Carlo assumptions')


def simulate_route(g, path, amount, start, n=4000, load=1.0, message_issue='none', seed=0, assumptions=MCAssumptions()):
    """Simulate n independent payments along one path. Returns per-run component minutes (DataFrame)."""
    if not isinstance(n,int) or not 1<=n<=100000: raise ValueError('Use 1–100000 simulation runs')
    if not np.isfinite(amount) or amount<=0 or not np.isfinite(load) or not .5<=load<=3:
        raise ValueError('Positive finite amount and load 0.5–3 required')
    if message_issue not in ('none','format','missing_reference'): raise ValueError('Unknown message condition')
    if len(path)<2 or len(path)!=len(set(path)) or any(not g.has_edge(a,b) for a,b in pairwise(path)):
        raise ValueError('Route must be simple and follow existing directed links')
    rng = np.random.default_rng(seed); a_ = assumptions
    t0 = to_clock(start); t = np.full(n, t0)
    comp = {k: np.zeros(n) for k in ('message_repair', 'window_wait', 'queue', 'processing', 'exception', 'liquidity_hold')}
    if a_.respect_windows and not g[path[0]][path[1]].get('always_open',False):
        o,c=institution_window(g,path[0])
        w=wait_until_open(t,UTC_OFFSET_HOURS[g.nodes[path[0]]['country']],o,c)
        comp['window_wait']+=w; t+=w
    if message_issue != 'none':
        comp['message_repair'] = rng.exponential(a_.message_repair_minutes, n); t += comp['message_repair']
    lim_nodes = {i['where'] for i in liquidity_issues(g, path, amount)}
    for a, b in pairwise(path):
        e = g[a][b]
        if a_.respect_windows and not e.get('always_open', False):  # instant-payment hops run 24/7
            o, c = institution_window(g, b)
            w = wait_until_open(t, UTC_OFFSET_HOURS[g.nodes[b]['country']], o, c); comp['window_wait'] += w; t += w
        rho = min(a_.max_rho, a_.utilisation_at_load_1 * load * 130 / e['capacity'])
        service = e['base_minutes']
        # M/M/1 stationary queue wait: point mass 1-rho at zero, exponential conditional on waiting.
        q = np.where(rng.random(n)<rho,rng.exponential(service/(1-rho),n),0.0)
        mu = np.log(service) - a_.processing_sigma ** 2 / 2
        proc = rng.lognormal(mu, a_.processing_sigma, n)
        fail = rng.random(n) > e['reliability']
        exc = np.where(fail, rng.gamma(2.0, a_.exception_mean_minutes / 2, n), 0.0)
        hold = rng.uniform(*a_.liquidity_hold, n) if (b in lim_nodes or f'{a}→{b}' in lim_nodes) else np.zeros(n)
        for k, v in (('queue', q), ('processing', proc), ('exception', exc), ('liquidity_hold', hold)): comp[k] += v
        t += q + proc + exc + hold
    out = pd.DataFrame(comp); out['total_minutes'] = t - t0; out['had_exception'] = comp['exception'] > 0
    return out


def summarise_simulation(sim, deadline_minutes=180):
    tot = sim.total_minutes
    return {'runs': len(sim), 'mean': float(tot.mean()), 'p50': float(tot.quantile(.5)), 'p90': float(tot.quantile(.9)),
            'p95': float(tot.quantile(.95)), 'p99': float(tot.quantile(.99)),
            'on_time_probability': float((tot <= deadline_minutes).mean()), 'exception_rate': float(sim.had_exception.mean()),
            'mean_components': {c: float(sim[c].mean()) for c in sim.columns if c not in ('total_minutes', 'had_exception')}}
