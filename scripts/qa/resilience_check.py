import sys, json; sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
from flowbridge.network import build_network, Scenario, HUBS, hub
from flowbridge.resilience import simulate_route, summarise_simulation, cascade, corridor_demand, bottlenecks
from flowbridge.settlement import wait_until_open, to_clock, window_table, UTC_OFFSET_HOURS, settlement_timeline
from flowbridge.data import generate_transactions
g = build_network(); o = {}
P = ['MY-E', 'SG-H', 'DE-E']
a = simulate_route(g, P, 10000, '2025-03-07T16:00Z', 2000, 1.0, 'none', 42); b = simulate_route(g, P, 10000, '2025-03-07T16:00Z', 2000, 1.0, 'none', 42)
c = simulate_route(g, P, 10000, '2025-03-07T16:00Z', 2000, 1.0, 'none', 7)
o['mc_same_seed_identical'] = bool(a.equals(b)); o['mc_other_seed_differs'] = not a.equals(c)
comp = [x for x in a.columns if x not in ('total_minutes', 'had_exception')]
o['components'] = comp; o['components_sum_to_total_maxdiff'] = float(np.abs(a[comp].sum(axis=1) - a.total_minutes).max())
o['all_non_negative'] = bool((a[comp] >= -1e-9).all().all())
s = summarise_simulation(a, 24 * 60); o['fri_p50_h'] = round(s['p50'] / 60, 2); o['quantiles_monotone'] = bool(s['p50'] <= s['p90'] <= s['p99'])
# load monotonicity (expected median wait rises with load)
o['p50_by_load'] = {L: round(summarise_simulation(simulate_route(g, P, 10000, '2025-03-04T02:00Z', 3000, L, 'none', 42), 1440)['p50'], 1) for L in (0.5, 1.0, 2.0, 2.5)}
o['message_defect_adds_time'] = bool(summarise_simulation(simulate_route(g, P, 10000, '2025-03-04T02:00Z', 3000, 1.0, 'format', 42), 1440)['p50'] > summarise_simulation(simulate_route(g, P, 10000, '2025-03-04T02:00Z', 3000, 1.0, 'none', 42), 1440)['p50'])
held = simulate_route(g, P, 155000, '2025-03-04T02:00Z', 2000, 1.0, 'none', 42); o['hold_applied_over_limit_min_max'] = [round(float(held.liquidity_hold.min()),1), round(float(held.liquidity_hold.max()),1)]
o['no_hold_under_limit'] = float(a.liquidity_hold.max())
# windows: Friday 16:00 UTC = Saturday 00:00 MY -> next open Monday 08:00 MY = Monday 00:00 UTC
from flowbridge.settlement import institution_window
def W(node, ts):
    op, cl = institution_window(g, node); off = UTC_OFFSET_HOURS[g.nodes[node]['country']]
    return round(wait_until_open(to_clock(pd.Timestamp(ts)), off, op, cl) / 60, 2)
o['MY_bank_wait_fri_1600utc_h(=Sat 00:00 local; expect 56h to Mon 08:00)'] = W('MY-E', '2025-03-07T16:00Z')
o['MY_bank_wait_tue_0200utc_h(=10:00 local; expect 0)'] = W('MY-E', '2025-03-04T02:00Z')
o['MY_bank_wait_tue_1100utc_h(=19:00 local; expect 13h)'] = W('MY-E', '2025-03-04T11:00Z')
o['US_hub_wait_tue_0400utc_h(=23:00 local Mon; expect 7h to 06:00)'] = W('US-H', '2025-03-04T04:00Z')
o['DE_bank_wait_sun_2300utc_h(=Mon 00:00 local; expect 8h)'] = W('DE-E', '2025-03-09T23:00Z')
o['utc_offsets'] = UTC_OFFSET_HOURS
dem = corridor_demand(generate_transactions(4000, 42))
for alpha in (0.0, 1.0, 3.0):
    r = cascade(g, dem, ['SG-H'], alpha); o[f'cascade_alpha_{alpha}'] = {'failed': r['final_failed'], 'unserved': round(r['final_unserved_share'], 3), 'converged': r.get('converged')}
o['cascade_two_hubs'] = cascade(g, dem, ['SG-H', 'HK-H'], 1.0)['final_failed']
print(json.dumps(o, indent=1, default=str))
