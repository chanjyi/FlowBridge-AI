"""Real-browser end-to-end QA for FlowBridge AI (Playwright + headless Chromium). Writes results JSON + screenshots."""
import json, os, sys, time, csv, io, traceback
from playwright.sync_api import sync_playwright

URL = 'http://127.0.0.1:8613'
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
R = {'steps': [], 'console_errors': [], 'page_errors': [], 'failed_requests': [], 'http_errors': [], 'timings_s': {}}
PAGES = ['Overview', 'Executive summary', 'Route optimizer', 'Network intelligence', 'Scenario lab', 'Resilience lab',
         'Message intelligence', 'Research & benchmarks', 'Model evaluation']


def step(name, fn):
    t0 = time.time()
    try:
        info = fn(); R['steps'].append({'step': name, 'ok': True, 'secs': round(time.time() - t0, 1), 'info': info})
    except Exception as e:
        R['steps'].append({'step': name, 'ok': False, 'secs': round(time.time() - t0, 1), 'error': f'{type(e).__name__}: {str(e)[:300]}'})
    print(R['steps'][-1]['step'], R['steps'][-1]['ok'], R['steps'][-1].get('error', R['steps'][-1].get('info', ''))
          if not R['steps'][-1]['ok'] else R['steps'][-1].get('info', ''), flush=True)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.on('console', lambda m: m.type == 'error' and R['console_errors'].append(m.text[:300]))
    pg.on('pageerror', lambda e: R['page_errors'].append(str(e)[:300]))
    pg.on('requestfailed', lambda r: R['failed_requests'].append(f"{r.url[:120]} {r.failure}"))
    pg.on('response', lambda r: r.status >= 400 and R['http_errors'].append(f'{r.status} {r.url[:120]}'))
    main = lambda: pg.locator('[data-testid="stMain"]')

    def settle(timeout=300):
        pg.wait_for_timeout(400)
        end = time.time() + timeout
        while time.time() < end:
            if pg.locator('[data-testid="stStatusWidget"]').count() == 0 or not pg.locator('[data-testid="stStatusWidget"]').first.is_visible():
                pg.wait_for_timeout(300)
                if pg.locator('[data-testid="stStatusWidget"]').count() == 0 or not pg.locator('[data-testid="stStatusWidget"]').first.is_visible():
                    return
            pg.wait_for_timeout(300)
        raise TimeoutError('app still running')

    def nav(label):
        t0 = time.time()
        pg.locator('[data-testid="stSidebar"]').get_by_text(label, exact=False).first.click(); settle()
        return round(time.time() - t0, 2)

    def exc_count():
        return pg.locator('[data-testid="stException"]').count()

    def shot(name, full=True):
        if full:
            h = pg.evaluate("Math.min(9000, document.querySelector('[data-testid=\"stMain\"]')?.scrollHeight || 900)")
            vp = pg.viewport_size; pg.set_viewport_size({'width': vp['width'], 'height': max(900, h)}); pg.wait_for_timeout(1200)
            pg.screenshot(path=f'{OUT}/{name}.png'); pg.set_viewport_size(vp); pg.wait_for_timeout(400)
        else:
            pg.screenshot(path=f'{OUT}/{name}.png')

    def tabs_cycle():
        names = []
        for t in pg.get_by_role('tab').all():
            try:
                if t.is_visible(): t.click(); settle(); names.append(t.inner_text().strip())
            except Exception: pass
        return names

    def select(label_or_locator, option):
        box = pg.get_by_label(label_or_locator).first if isinstance(label_or_locator, str) else label_or_locator
        box.click(); pg.get_by_role('option', name=option, exact=True).first.click(); settle()

    def download(button_text):
        with pg.expect_download(timeout=60000) as d:
            pg.get_by_role('button', name=button_text).first.click()
        path = d.value.path(); data = open(path, 'rb').read()
        return d.value.suggested_filename, data

    # ---------------- initial load
    t0 = time.time(); pg.goto(URL, timeout=120000); pg.wait_for_selector('text=Current payment case', timeout=600000); settle(600)
    R['timings_s']['initial_load_cold'] = round(time.time() - t0, 1)

    # ---------------- every page: load, exceptions, tabs, screenshot
    for label in PAGES:
        def visit(label=label):
            secs = nav(label); R['timings_s'][f'switch_to_{label}'] = secs
            shot('page_' + label.split()[0].lower().replace('&', ''))
            tabs = tabs_cycle()
            return {'switch_s': secs, 'exceptions': exc_count(), 'tabs': tabs}
        step(f'page: {label}', visit)

    # ---------------- second pass page switch (cached)
    def second_pass():
        return {l: nav(l) for l in PAGES}
    step('repeated navigation (cached)', second_pass)

    # ---------------- Overview interactions
    def overview():
        nav('Overview'); info = {}
        tabs = [t.inner_text().strip() for t in pg.get_by_role('tab').all() if t.is_visible()]
        info['tabs'] = tabs
        pg.get_by_role('tab', name='Riskiest corridors').click(); settle()
        info['risky_tab_rows'] = pg.locator('[data-testid="stDataFrame"]').count()
        pg.get_by_placeholder('Search ID or route').first.fill('SIM-0000010') if pg.get_by_placeholder('Search ID or route').count() else pg.get_by_label('Search ID or route').first.fill('SIM-0000010')
        pg.keyboard.press('Enter'); settle()
        info['search_caption'] = [c.inner_text()[:90] for c in pg.locator('[data-testid="stCaptionContainer"]').all() if 'matching synthetic records' in c.inner_text()][:1]
        name, data = download('Download filtered transactions (CSV)')
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        info['filtered_csv'] = {'file': name, 'rows': len(rows), 'ids': [r['transaction_id'] for r in rows][:3]}
        box = pg.get_by_placeholder('Search ID or route') if pg.get_by_placeholder('Search ID or route').count() else pg.get_by_label('Search ID or route')
        box.first.fill(''); pg.keyboard.press('Enter'); settle()
        name, data = download('⬇ Download full synthetic dataset')
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        info['full_csv'] = {'file': name, 'rows': len(rows), 'cols': len(rows[0]), 'origin': sorted({r['data_origin'] for r in rows})}
        return info
    step('overview: tabs, search, CSV downloads', overview)

    # ---------------- Journey: risky corridor -> network -> route -> scenario -> resilience -> messages -> executive
    J = {}
    def journey():
        nav('Overview')
        # take the corridor at the top of the riskiest table text
        pg.get_by_role('tab', name='Riskiest corridors').click(); settle()
        txt = main().inner_text()
        # filter explorer by status Delayed and pick first payment
        select('Status', 'Delayed') if pg.get_by_label('Status').count() else None
        case_box = pg.get_by_label('Payment to investigate').first
        case_id = case_box.inner_text().strip().split('\n')[0]
        pg.get_by_role('button', name='Investigate selected payment').click(); settle()
        banner = pg.get_by_text('Current payment case').first.inner_text()
        J['case_id'] = case_id; J['banner_after_investigate'] = banner
        J['landed_on_network'] = pg.get_by_text('Network intelligence', exact=False).count() > 0 and 'topological paths' in main().inner_text()
        out = {}
        for label in ['Route optimizer', 'Scenario lab', 'Resilience lab', 'Message intelligence', 'Executive summary']:
            nav(label); out[label] = {'banner_same': pg.get_by_text('Current payment case').first.inner_text() == banner, 'exceptions': exc_count()}
            if label == 'Route optimizer':
                out[label]['amount_field'] = pg.get_by_label('Amount (MYR equivalent)').first.input_value()
            if label == 'Scenario lab':
                select('Unavailable correspondent hub', 'SG-H'); out[label]['outage_set'] = True
            if label == 'Resilience lab':
                out[label]['outage_carried'] = 'SG-H' in pg.get_by_label('Unavailable hub for this payment').first.inner_text()
            if label == 'Message intelligence':
                out[label]['delay_amount'] = pg.get_by_label('Delay illustration amount (MYR equivalent)').first.input_value() if pg.get_by_label('Delay illustration amount (MYR equivalent)').count() else 'shown after validation'
            if label == 'Executive summary':
                name, data = download('Download current payment case (.md)')
                md = data.decode(); out[label]['case_md'] = {'file': name, 'has_case_id': case_id in md, 'stress_mentions_SG-H': 'SG-H' in md}
                name, data = download('⬇ Download executive brief (.md)')
                out[label]['exec_brief'] = {'file': name, 'bytes': len(data), 'worst_hub_line': [l for l in data.decode().splitlines() if 'single-hub' in l][:1]}
        J['pages'] = out
        return J
    pass  # covered by e2e_part2/part3: journey: Overview → Network → Route → Scenario → Resilience → Messages → Executive

    # ---------------- Route optimizer controls and extremes
    def route_controls():
        nav('Route optimizer'); info = {}
        rec0 = pg.get_by_text('FlowBridge recommended eligible route', exact=False).first.locator('..').inner_text()[:160]
        s = pg.get_by_role('slider', name='⚡ Speed priority')
        s.focus(); [s.press('ArrowLeft') for _ in range(5)]; settle()
        f = pg.get_by_role('slider', name='💰 Fee priority'); f.focus(); f.press('End'); settle()
        rec1 = pg.get_by_text('FlowBridge recommended eligible route', exact=False).first.locator('..').inner_text()[:160]
        info['recommendation_changes_with_priorities'] = rec0 != rec1
        info['tabs'] = tabs_cycle()
        info['why_eta_method'] = 'TreeSHAP' in main().inner_text()
        amt = pg.get_by_label('Amount (MYR equivalent)').first; amt.fill('250000'); amt.press('Enter'); settle()
        info['no_route_message'] = 'largest amount this corridor carries' in main().inner_text()
        pg.get_by_role('button', name='Use RM 200,000 (largest supported amount)').click(); settle()
        info['after_cap_amount'] = pg.get_by_label('Amount (MYR equivalent)').first.input_value()
        info['routes_after_cap'] = 'FlowBridge recommended eligible route' in main().inner_text()
        amt = pg.get_by_label('Amount (MYR equivalent)').first; amt.fill('99'); amt.press('Enter'); settle()
        info['below_min_clamped_to'] = pg.get_by_label('Amount (MYR equivalent)').first.input_value()
        amt.fill('10000'); amt.press('Enter'); settle()
        for n in ('⚡ Speed priority', '💰 Fee priority', '🛡️ Low delay-risk priority'):
            sl = pg.get_by_role('slider', name=n); sl.focus(); sl.press('Home'); settle()
        info['all_zero_weights_error'] = 'Set at least one priority above zero' in main().inner_text()
        for n, v in (('⚡ Speed priority', 50), ('💰 Fee priority', 30), ('🛡️ Low delay-risk priority', 20)):
            sl = pg.get_by_role('slider', name=n); sl.focus(); sl.press('Home'); [sl.press('ArrowRight') for _ in range(v)]
        settle()
        info['exceptions'] = exc_count()
        return info
    step('route optimizer: priorities, tabs, extremes, empty states', route_controls)

    # ---------------- Scenario lab: fee multiplier extreme -> warning
    def scenario():
        nav('Scenario lab'); info = {}
        sl = pg.get_by_role('slider', name='Base fee multiplier'); sl.focus(); sl.press('End'); settle()
        info['extrapolation_warning'] = 'Extrapolation warning' in main().inner_text()
        sl.focus(); [sl.press('ArrowLeft') for _ in range(10)]; settle()
        ld = pg.get_by_role('slider', name='Traffic load multiplier'); ld.focus(); ld.press('End'); settle()
        info['stress_metrics'] = [m.inner_text().replace('\n', ' ')[:60] for m in pg.locator('[data-testid="stMetric"]').all()][:4]
        select('Unavailable correspondent hub', 'None')
        info['exceptions'] = exc_count()
        return info
    step('scenario lab: fee/load extremes and outage', scenario)

    # ---------------- Resilience lab
    def resilience():
        nav('Resilience lab'); info = {}
        tg = pg.get_by_label('Include routes over fictional liquidity limits (simulated liquidity hold)')
        tg.first.check(force=True); settle()
        info['hold_toggle_on'] = True
        info['tabs'] = tabs_cycle()
        info['exceptions'] = exc_count()
        return info
    step('resilience lab: toggle and tabs', resilience)

    # ---------------- Message intelligence: examples, upload, brief downloads, detectors
    def messages():
        nav('Message intelligence'); info = {'examples': {}}
        box = pg.get_by_label('Load an example (fictional identifiers)').first
        box.click(); opts = [o.inner_text() for o in pg.get_by_role('option').all()]; pg.keyboard.press('Escape')
        for o in opts:
            select(pg.get_by_label('Load an example (fictional identifiers)').first, o)
            pg.get_by_role('button', name='Validate & classify').click(); settle()
            card = pg.get_by_text('Overall status').first.locator('..').inner_text().split('\n')
            info['examples'][o] = card[1] if len(card) > 1 else card
        xml_path = os.path.join(OUT, 'upload_test.xml')
        open(xml_path, 'w').write('<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><Document>&x;</Document>')
        pg.locator('input[type="file"]').first.set_input_files(xml_path); settle()
        pg.get_by_role('button', name='Validate & classify').click(); settle()
        info['uploaded_xxe_status'] = pg.get_by_text('Overall status').first.locator('..').inner_text().split('\n')[1]
        pg.get_by_role('button', name='Remove upload_test.xml').first.click() if pg.get_by_role('button', name='Remove upload_test.xml').count() else None
        settle()
        select(pg.get_by_label('Load an example (fictional identifiers)').first, 'Valid fictional message')
        pg.get_by_role('button', name='Validate & classify').click(); settle()
        name, data = download('⬇ Download message investigation brief (.md)')
        info['message_brief'] = {'file': name, 'bytes': len(data), 'disclaimer': 'not a fraud' in data.decode()}
        pg.get_by_role('tab', name='Anomaly monitor').click(); settle()
        for m in ('Isolation forest (multivariate)', 'Ensemble (mean percentile)', 'Robust z-score (default, interpretable)'):
            select(pg.get_by_label('Detector').first, m)
        info['detectors_ok'] = exc_count() == 0
        pg.get_by_role('tab', name='Investigation brief').click(); settle()
        name, data = download('⬇ Download investigation brief (.md)')
        info['transaction_brief'] = {'file': name, 'bytes': len(data), 'disclaimer': 'not a fraud' in data.decode()}
        info['exceptions'] = exc_count()
        return info
    step('message intelligence: 11 examples, upload, detectors, downloads', messages)

    # ---------------- Research & evaluation buttons
    def research():
        nav('Research & benchmarks'); info = {'tabs': tabs_cycle()}
        pg.get_by_role('tab', name='Corridor costs (World Bank)').click(); settle()
        txt = main().inner_text(); info['attribution_visible'] = 'Remittance Prices Worldwide' in txt and 'CC BY 4.0' in txt
        info['exceptions'] = exc_count(); return info
    step('research: tabs and attribution', research)

    def evaluation():
        nav('Model evaluation'); info = {}
        for t in pg.get_by_role('tab').all():
            if t.is_visible(): t.click(); settle()
            if pg.get_by_role('button', name='Run model-family comparison').count() and pg.get_by_role('button', name='Run model-family comparison').first.is_visible():
                t0 = time.time(); pg.get_by_role('button', name='Run model-family comparison').first.click(); settle(900); info['model_comparison_s'] = round(time.time() - t0, 1)
            if pg.get_by_role('button', name='Run rolling-origin validation').count() and pg.get_by_role('button', name='Run rolling-origin validation').first.is_visible():
                t0 = time.time(); pg.get_by_role('button', name='Run rolling-origin validation').first.click(); settle(900); info['rolling_s'] = round(time.time() - t0, 1)
        name, data = download('⬇ Download evaluation JSON'); j = json.loads(data)
        info['eval_json'] = {'file': name, 'mae': round(j['duration']['mae'], 3)}
        info['exceptions'] = exc_count(); shot('page_model_after_runs'); return info
    step('model evaluation: comparison + rolling buttons, JSON download', evaluation)

    # ---------------- Plotly controls (play/pause, hover, zoom)
    def plotly():
        nav('Route optimizer'); info = {}
        play = pg.locator('.updatemenu-button').first
        info['play_controls'] = pg.locator('.updatemenu-button').count()
        if info['play_controls']:
            play.click(); pg.wait_for_timeout(1500)
        plots = pg.locator('.js-plotly-plot'); info['plots'] = plots.count()
        bb = plots.nth(min(1, plots.count() - 1)).bounding_box()
        if bb:
            pg.mouse.move(bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2); pg.wait_for_timeout(600)
            info['hover_label_shown'] = pg.locator('.hoverlayer .hovertext').count() > 0
        return info
    pass  # covered by e2e_part2/part3: plotly: play/pause, hover

    # ---------------- refresh behaviour
    def refresh():
        nav('Scenario lab'); pg.reload(); pg.wait_for_selector('text=Current payment case', timeout=300000); settle()
        return {'after_reload_page': 'Overview' if 'Smarter routes' in main().inner_text() else 'other', 'exceptions': exc_count()}
    step('page refresh', refresh)

    # ---------------- responsive + keyboard
    def responsive():
        out = {}
        for name, (w, h) in {'tablet': (820, 1180), 'mobile': (390, 844)}.items():
            pg.set_viewport_size({'width': w, 'height': h}); pg.wait_for_timeout(1500)
            nav('Overview') if pg.locator('[data-testid="stSidebar"]').is_visible() else None
            pg.screenshot(path=f'{OUT}/{name}_overview.png')
            out[name] = {'horizontal_overflow_px': pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")}
        pg.set_viewport_size({'width': 1440, 'height': 900}); pg.wait_for_timeout(800)
        pg.keyboard.press('Tab'); pg.keyboard.press('Tab')
        out['keyboard_focus_tag'] = pg.evaluate("document.activeElement && document.activeElement.tagName + ' ' + (document.activeElement.getAttribute('aria-label')||document.activeElement.innerText||'').slice(0,40)")
        return out
    pass  # covered by e2e_part2/part3: responsive and keyboard
    b.close()

json.dump(R, open(f'{OUT}/e2e_results.json', 'w'), indent=1, default=str)
print('SUMMARY steps ok', sum(s['ok'] for s in R['steps']), '/', len(R['steps']), '| console errors', len(R['console_errors']),
      '| page errors', len(R['page_errors']), '| failed requests', len(R['failed_requests']), '| http>=400', len(R['http_errors']))
