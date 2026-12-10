"""Fictional settlement constraints: operating windows and per-institution liquidity limits.

Every window and limit below is an invented assumption for the simulation, not a description of any real
bank, payment system or regulator. UTC offsets are standard offsets with daylight saving time ignored.
"""
import numpy as np
import pandas as pd
from .network import COUNTRIES

UTC_OFFSET_HOURS = {'MY': 8, 'SG': 8, 'TH': 7, 'ID': 7, 'PH': 8, 'IN': 5.5, 'HK': 8,
                    'GB': 0, 'DE': 1, 'US': -5, 'AU': 10, 'JP': 9}
# Local operating windows (Mon–Fri). Correspondent hubs are assumed to run extended hours.
WINDOWS = {'Endpoint': (8.0, 18.0), 'Correspondent': (6.0, 22.0)}
# Largest single payment (MYR equivalent) an institution will relay without a liquidity hold. Fictional.
LIQUIDITY_LIMIT_MYR = {'SG-H': 150_000, 'HK-H': 200_000, 'GB-H': 120_000, 'US-H': 250_000}
DIRECT_LINK_LIMIT_MYR = 60_000  # fictional bilateral (endpoint→endpoint) arrangements
EPOCH_MONDAY = pd.Timestamp('2024-01-01', tz='UTC')  # a Monday; minute 0 of the simulation clock


def to_clock(ts):
    """UTC timestamp -> minutes since EPOCH_MONDAY."""
    ts = pd.Timestamp(ts)
    if pd.isna(ts): raise ValueError('Initiation timestamp is required')
    ts = ts.tz_localize('UTC') if ts.tzinfo is None else ts.tz_convert('UTC')
    return (ts - EPOCH_MONDAY).total_seconds() / 60


def wait_until_open(t, offset_hours, open_h, close_h):
    """Minutes to next Mon–Fri opening; overnight sessions belong to their opening day.

    Fixed standard offsets are intentional; this does not implement DST or holidays.
    """
    t = np.asarray(t, dtype=float)
    if not np.isfinite(t).all() or not np.isfinite(offset_hours) or not (0 <= open_h < 24 and 0 <= close_h <= 24) or open_h == close_h:
        raise ValueError('Finite time and distinct valid opening/closing hours are required')
    local = t + offset_hours * 60
    day = np.floor(local / 1440)
    wait = np.full_like(local,np.inf)
    duration = (close_h - open_h) % 24 or 24
    for delta in range(-1,8):
        opening_day=day+delta
        opening=opening_day*1440+open_h*60
        closing=opening+duration*60
        valid=(opening_day.astype(int)%7<5)&(local<closing)
        wait=np.minimum(wait,np.where(valid,np.maximum(0,opening-local),np.inf))
    return wait


def institution_window(g, node):
    return WINDOWS[g.nodes[node]['role']]


def window_table(g):
    rows = []
    for n, d in g.nodes(data=True):
        o, c = WINDOWS[d['role']]; off = UTC_OFFSET_HOURS[d['country']]
        rows.append({'institution': n, 'market': COUNTRIES[d['country']][0], 'role': d['role'],
                     'local_window': f'{int(o):02d}:00–{int(c):02d}:00 Mon–Fri', 'utc_offset': off,
                     'utc_window': f'{(o - off) % 24:04.1f}–{(c - off) % 24:04.1f} UTC'.replace('.0', ':00').replace('.5', ':30'),
                     'liquidity_limit_myr': LIQUIDITY_LIMIT_MYR.get(n)})
    return pd.DataFrame(rows)


def path_amount_limit(g, path):
    """Largest amount (MYR) a path carries without breaching a fictional limit: the tightest limit on it."""
    limits = [LIQUIDITY_LIMIT_MYR[n] for n in path[1:-1] if n in LIQUIDITY_LIMIT_MYR]
    limits += [DIRECT_LINK_LIMIT_MYR for a, b in zip(path, path[1:])
               if g.nodes[a]['role'] == 'Endpoint' and g.nodes[b]['role'] == 'Endpoint']
    return float(min(limits)) if limits else float('inf')


def corridor_amount_limit(g, paths):
    """Largest amount any of the given paths carries within fictional limits (0 when there is no path)."""
    return max((path_amount_limit(g, p) for p in paths), default=0.0)


def liquidity_issues(g, path, amount):
    """Institutions or direct links on the path whose fictional limit is below the amount."""
    issues = []
    for node in path[1:-1]:
        lim = LIQUIDITY_LIMIT_MYR.get(node)
        if lim is not None and amount > lim:
            issues.append({'where': node, 'limit_myr': lim, 'kind': 'correspondent liquidity limit'})
    for a, b in zip(path, path[1:]):
        if g.nodes[a]['role'] == 'Endpoint' and g.nodes[b]['role'] == 'Endpoint' and amount > DIRECT_LINK_LIMIT_MYR:
            issues.append({'where': f'{a}→{b}', 'limit_myr': DIRECT_LINK_LIMIT_MYR, 'kind': 'bilateral link limit'})
    return issues


def settlement_timeline(g, path, start, processing_minutes=None):
    """Deterministic walk along a path using fictional base minutes and operating windows."""
    t = to_clock(start); rows = []
    if len(path)<2 or any(not g.has_edge(a,b) for a,b in zip(path,path[1:])):
        raise ValueError('A connected directed route is required')
    o,c=institution_window(g,path[0])
    sender_wait=float(wait_until_open(t,UTC_OFFSET_HOURS[g.nodes[path[0]]['country']],o,c))
    rows.append({'hop':f'{path[0]} initiation','arrive_utc':EPOCH_MONDAY+pd.Timedelta(t,'min'),
                 'window_wait_min':sender_wait,'processing_min':0.0})
    t+=sender_wait
    for i, (a, b) in enumerate(zip(path, path[1:])):
        o, c = institution_window(g, b)
        w = float(wait_until_open(t, UTC_OFFSET_HOURS[g.nodes[b]['country']], o, c))
        proc = float(processing_minutes[i]) if processing_minutes is not None else float(g[a][b]['base_minutes'])
        rows.append({'hop': f'{a} → {b}', 'arrive_utc': EPOCH_MONDAY + pd.Timedelta(t, 'min'), 'window_wait_min': w, 'processing_min': proc})
        t += w + proc
    return pd.DataFrame(rows), t - to_clock(start)
