import sys, time, json, resource; sys.path.insert(0, sys.argv[1])
import pandas as pd
from flowbridge.data import generate_transactions
from flowbridge.model import train_models, predict
from flowbridge.network import build_network
from flowbridge.optimizer import rank_routes
from flowbridge.resilience import simulate_route
from flowbridge.data import feature_row
o = {}; g = build_network()
for n in [int(x) for x in sys.argv[2].split(',')]:
    t = time.perf_counter(); d = generate_transactions(n, 42); o[f'generate_{n}_s'] = round(time.perf_counter() - t, 2)
    t = time.perf_counter(); b = train_models(d, 42); o[f'train_{n}_s'] = round(time.perf_counter() - t, 2)
ts = pd.Timestamp('2025-03-04T10:00Z')
rows = [feature_row(g, ['MY-E', 'SG-H', 'DE-E'], 10000, ts, 'none')]
t = time.perf_counter(); [predict(b, rows) for _ in range(20)]; o['predict_one_route_ms'] = round((time.perf_counter() - t) / 20 * 1000, 1)
t = time.perf_counter(); [rank_routes(g, b, 'MY', 'DE', 10000, ts) for _ in range(10)]; o['rank_routes_9_paths_ms'] = round((time.perf_counter() - t) / 10 * 1000, 1)
t = time.perf_counter(); simulate_route(g, ['MY-E', 'SG-H', 'DE-E'], 10000, ts, 10000, 1.0, 'none', 42); o['monte_carlo_10k_runs_ms'] = round((time.perf_counter() - t) * 1000, 1)
o['peak_rss_mb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
print(json.dumps(o))
