"""Phase 5: real-world aggregate benchmarks and research-based scenario analysis.

Real data (World Bank RPW corridor averages, G20 targets/KPIs, payment-infrastructure facts) are loaded from
data/benchmarks/ with their provenance (see data/benchmarks/SOURCES.md). They are never used to train the models
and are always shown next to — never merged into — simulated values.

The Nexus overlay is a *conceptual* what-if inspired by public descriptions of BIS Project Nexus (multilateral
interlinking of domestic instant payment systems). Every parameter is an illustrative assumption; it does not
model the actual Nexus scheme, its fees, limits, FX arrangements or rulebook. Nexus was not live as of Dec 2026.
"""
from dataclasses import dataclass
from pathlib import Path
import pandas as pd
from .network import eligible_routes, route_attributes, endpoint
from .optimizer import rank_routes

BENCH_DIR = Path(__file__).resolve().parents[1] / 'data' / 'benchmarks'
RPW_ATTRIBUTION = 'The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org'
ILLUSTRATIVE_MYR_PER_USD = 4.5   # fixed teaching constant for comparisons, not a market exchange rate
NEXUS_MEMBERS = ('IN', 'ID', 'MY', 'PH', 'SG', 'TH')  # Nexus Global Payments members as of Dec 2026 (see SOURCES.md)
GATEWAY = 'NX-G'


# ------------------------------------------------------------------ loaders
def load_rpw():
    df = pd.read_csv(BENCH_DIR / 'rpw_corridors_2025q3.csv')
    df['corridor'] = df.source + ' → ' + df.destination
    return df


def load_targets():
    return pd.read_csv(BENCH_DIR / 'g20_targets.csv')


def load_infrastructure():
    return pd.read_csv(BENCH_DIR / 'payment_infrastructure.csv')


def _first_number(text):
    import re
    m = re.search(r'\d+(?:\.\d+)?', str(text))
    return float(m.group()) if m else None


# Target rows in g20_targets.csv used by the bullet chart: (segment, area, phrase in `target`) -> chart label.
G20_BULLETS = [(('Retail', 'Speed', 'within one hour'), 'Retail: % delivered within 1 hour'),
               (('Retail', 'Speed', 'one business day'), 'Retail: % within 1 business day'),
               (('Retail', 'Cost', 'Global average cost'), 'Retail P2P: average cost (%)'),
               (('Remittances', 'Cost', 'Global average cost'), 'Remittances: average cost USD 200 (%)'),
               (('Retail', 'Transparency', 'disclose'), 'Transparency: % services disclosing cost & speed')]


def g20_target_points(targets=None):
    """Target and latest published KPI per bullet, parsed from data/benchmarks/g20_targets.csv (not hard-coded).

    For the retail cost row the KPI cell lists P2P / P2B / B2B; the first value (P2P) is used.
    """
    t = load_targets() if targets is None else targets
    out = []
    for (segment, area, phrase), label in G20_BULLETS:
        row = t[(t.segment == segment) & (t.area == area) & t.target.str.contains(phrase, case=False, regex=False)]
        if len(row) != 1:
            raise ValueError(f'Expected one G20 target row for {segment}/{area}/{phrase}, found {len(row)}')
        r = row.iloc[0]
        out.append({'label': label, 'target': _first_number(r.target_value), 'real': _first_number(r.latest_kpi_value),
                    'kpi_year': r.kpi_year, 'unit': '%'})
    return out


def rpw_target_summary(rpw=None):
    rpw = load_rpw() if rpw is None else rpw
    c = rpw.avg_total_cost_pct_usd200
    return {'corridors': len(rpw), 'mean_pct': float(c.mean()), 'median_pct': float(c.median()),
            'min_pct': float(c.min()), 'max_pct': float(c.max()),
            'share_above_5pct': float((c > 5).mean()), 'share_above_3pct': float((c > 3).mean()),
            'share_at_or_below_3pct': float((c <= 3).mean()),
            'cheapest': rpw.loc[c.idxmin(), 'corridor'], 'most_expensive': rpw.loc[c.idxmax(), 'corridor']}


def benchmark_table(g, bundle, usd_amount=200, timestamp='2025-03-04T10:00Z'):
    """RPW corridor averages next to FlowBridge's *simulated* cost for the same corridor and amount.

    Simulated cost = predicted fee on the lowest-fee eligible fictional route ÷ amount. It excludes FX margin
    (FlowBridge performs no FX), so the two columns measure different things; the gap is descriptive only.
    """
    if usd_amount not in (200,500): raise ValueError('RPW benchmarks are available only for USD 200 or USD 500')
    rpw = load_rpw(); amount = usd_amount * ILLUSTRATIVE_MYR_PER_USD; rows = []
    for r in rpw.itertuples():
        ranked, _ = rank_routes(g, bundle, r.source, r.destination, amount, timestamp, weights=(0, 1, 0))
        if ranked.empty: continue
        best = ranked.iloc[0]
        rows.append({'corridor': r.corridor, 'source': r.source, 'destination': r.destination,
                     'rpw_cost_pct': getattr(r,f'avg_total_cost_pct_usd{usd_amount}'), 'rpw_cost_pct_usd500': r.avg_total_cost_pct_usd500,
                     'simulated_fee_pct': float(best.predicted_fee_myr / amount * 100),
                     'simulated_minutes': float(best.predicted_minutes), 'simulated_route': best.route,
                     'above_remittance_corridor_target_5pct': r.avg_total_cost_pct_usd200 > 5,
                     'above_retail_corridor_target_3pct': r.avg_total_cost_pct_usd200 > 3,
                     'nexus_member_pair': r.source in NEXUS_MEMBERS and r.destination in NEXUS_MEMBERS})
    out = pd.DataFrame(rows)
    out.attrs.update({'amount_myr': amount, 'usd_amount': usd_amount, 'myr_per_usd': ILLUSTRATIVE_MYR_PER_USD})
    return out


def simulated_g20_kpis(df, small_amount_myr=2_250):
    """Synthetic-network analogues of the G20 KPIs (labelled: generated data, not measurements)."""
    small = df[df.amount_myr <= small_amount_myr]
    return {'within_1h': float((df.duration_minutes <= 60).mean()),
            'within_1_business_day': float((df.duration_minutes <= 24 * 60).mean()),
            'mean_fee_pct_small': float((small.fee_myr / small.amount_myr).mean() * 100) if len(small) else float('nan'),
            'small_payment_rows': int(len(small))}


# ------------------------------------------------------------------ conceptual Nexus overlay
@dataclass(frozen=True)
class NexusAssumptions:
    """Illustrative parameters for an IPS-interlinking what-if. Not the real Nexus scheme."""
    hop_minutes: float = 0.5          # each IPS hop (sender IPS → gateway → receiver IPS); BIS cites ~60 s end-to-end in most cases
    fee_myr: float = 1.0              # flat fee per payment, illustrative
    fx_spread_pct: float = 0.5        # FX provider spread, illustrative
    per_payment_limit_myr: float = 20_000  # illustrative cap; real IPS limits differ by country and change over time
    reliability: float = 0.998        # per hop, illustrative
    capacity: int = 2000              # high capacity index → negligible queueing


def nexus_network(g, members=NEXUS_MEMBERS, a=NexusAssumptions()):
    """Copy of the fictional graph plus a gateway node linking member endpoints 24/7 (always-open IPS hops)."""
    gn = g.copy()
    gn.add_node(GATEWAY, country='SG', currency='SGD', lat=6.0, lon=92.0, role='Gateway')  # drawn in open water for legibility; location is symbolic
    for m in members:
        e = endpoint(m)
        for u, v in ((e, GATEWAY), (GATEWAY, e)):
            gn.add_edge(u, v, base_minutes=a.hop_minutes, fee_myr=a.fee_myr / 2, reliability=a.reliability,
                        capacity=a.capacity, always_open=True, channel='ips')
    return gn


def nexus_path(source, destination, members=NEXUS_MEMBERS):
    if source in members and destination in members and source != destination:
        return [endpoint(source), GATEWAY, endpoint(destination)]
    return None


def compare_nexus(g, source, destination, amount, start, n=3000, load=1.0, seed=0, a=NexusAssumptions(), deadline_minutes=60):
    """Monte Carlo: fastest correspondent route (fictional windows) vs conceptual Nexus-style IPS link."""
    from .resilience import simulate_route, summarise_simulation
    paths = eligible_routes(g, source, destination)
    if not paths: raise ValueError('No eligible correspondent route for this corridor')
    corr = min(paths, key=lambda p: (route_attributes(g, p)['base_minutes'], len(p), p))
    corr_sim = simulate_route(g, corr, amount, start, n, load, 'none', seed)
    out = {'correspondent': {'path': corr, 'fee_myr': route_attributes(g, corr)['base_fee_myr'],
                             'fee_note': 'fictional link fees, excludes FX margin',
                             **summarise_simulation(corr_sim, deadline_minutes)}, 'nexus': None, 'sims': {'Correspondent': corr_sim}}
    p = nexus_path(source, destination)
    if p is None:
        out['nexus_reason'] = 'Both markets must be Nexus members (IN, ID, MY, PH, SG, TH).'
    elif amount > a.per_payment_limit_myr:
        out['nexus_reason'] = f'Amount exceeds the illustrative per-payment cap of RM {a.per_payment_limit_myr:,.0f}.'
    else:
        gn = nexus_network(g, a=a)
        nx_sim = simulate_route(gn, p, amount, start, n, load, 'none', seed)
        out['nexus'] = {'path': p, 'fee_myr': a.fee_myr + amount * a.fx_spread_pct / 100,
                        'fee_note': f'illustrative: RM {a.fee_myr:.2f} + {a.fx_spread_pct:.2f}% FX spread',
                        **summarise_simulation(nx_sim, deadline_minutes)}
        out['sims']['Nexus-style IPS link'] = nx_sim
    return out
