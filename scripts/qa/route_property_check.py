"""Exhaustive route-recommendation invariants (QA script; not part of the app)."""
import sys, itertools, time, json
sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
from flowbridge.data import generate_transactions
from flowbridge.model import train_models
from flowbridge.network import COUNTRIES, HUBS, Scenario, build_network, endpoint, hub, eligible_routes
from flowbridge.optimizer import rank_routes, backup_route, SCALES
from flowbridge.settlement import liquidity_issues
g = build_network(); df = generate_transactions(4000, 42); b = train_models(df, 42, 30)
ts = pd.Timestamp('2025-03-04T10:00Z')
amounts = [100, 5000, 60000, 60001, 120001, 150001, 200001, 250000]
outages = [None] + [hub(h) for h in HUBS]
weights = [(50, 30, 20), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1)]
viol = []; n = 0; empty = 0; t0 = time.time()
for a, z in itertools.permutations(COUNTRIES, 2):
    for amt in amounts:
        for out in outages:
            sc = Scenario(outage=out)
            for w in weights[:1] if (amt not in (5000,) or out) else weights:
                r, feats = rank_routes(g, b, a, z, amt, ts, w, sc)
                n += 1
                if r.empty:
                    empty += 1
                    # empty must mean: no topological path, or every path breaches a limit
                    if any(not liquidity_issues(g, p, amt) for p in eligible_routes(g, a, z, sc)):
                        viol.append(('empty_but_feasible', a, z, amt, out))
                    continue
                for route in r.route:
                    p = route.split(' > ')
                    if len(set(p)) != len(p): viol.append(('cycle', route))
                    if not 1 <= len(p) - 1 <= 3: viol.append(('hops', route))
                    if p[0] != endpoint(a) or p[-1] != endpoint(z): viol.append(('ends', route))
                    if any(not g.has_edge(x, y) for x, y in zip(p, p[1:])): viol.append(('edge', route))
                    if any(g.nodes[x]['role'] != 'Correspondent' for x in p[1:-1]): viol.append(('intermediary', route))
                    if out and out in p: viol.append(('outage', route, out))
                    if liquidity_issues(g, p, amt): viol.append(('liquidity', route, amt))
                if not (np.diff(r.objective_score.to_numpy()) >= -1e-12).all(): viol.append(('order', a, z))
                v = r[list(SCALES)].to_numpy()
                brute = [not any((o <= x).all() and (o < x).any() for o in v) for x in v]
                if brute != list(r.pareto_efficient): viol.append(('pareto', a, z, amt))
                for i, col in enumerate(SCALES):
                    if w == tuple(int(k == i) for k in range(3)) and r.iloc[0][col] > r[col].min() + 1e-9:
                        viol.append(('weight', col, a, z))
                bk = backup_route(r)
                if bk is not None and set(bk.route.split(' > ')[1:-1]) & set(r.iloc[0].route.split(' > ')[1:-1]):
                    viol.append(('backup_shared', a, z))
print(json.dumps({'rankings': n, 'empty': empty, 'violations': len(viol), 'first': viol[:10], 'seconds': round(time.time() - t0, 1)}))
