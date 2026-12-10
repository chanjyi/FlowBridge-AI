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

    t0 = time.time(); pg.goto(URL, timeout=120000); pg.wait_for_selector('text=Current payment case', timeout=600000); settle(600)
    def sel_by_text(label, option):
        box = pg.get_by_role('combobox', name=label).first
        box.scroll_into_view_if_needed(); box.click(); pg.wait_for_timeout(300); box.fill(option); pg.wait_for_timeout(300); box.press('Enter'); settle()
        assert box.input_value() == option, (label, box.input_value())
    J = {}
    def journey():
        nav('Overview')
        pg.get_by_role('tab', name='Riskiest corridors').click(); settle()
        risky = pg.locator('[data-testid="stDataFrame"]').first.inner_text()[:200]
        sel_by_text('Status', 'Delayed')
        case_id = pg.get_by_role('combobox', name='Payment to investigate').first.input_value()
        pg.get_by_role('button', name='Investigate selected payment').click(); settle()
        banner = pg.get_by_text('Current payment case').first.inner_text()
        J.update(case_id=case_id, banner=banner, landed_on_network='topological paths' in main().inner_text())
        out = {}
        for label in ['Route optimizer', 'Scenario lab', 'Resilience lab', 'Message intelligence', 'Executive summary']:
            nav(label); out[label] = {'banner_same': pg.get_by_text('Current payment case').first.inner_text() == banner, 'exceptions': exc_count()}
            if label == 'Route optimizer':
                out[label]['amount_field'] = pg.get_by_label('Amount (MYR equivalent)').first.input_value()
                out[label]['has_recommendation_or_empty_state'] = ('RECOMMENDED' in main().inner_text().upper()) or ('No eligible route' in main().inner_text())
            if label == 'Scenario lab':
                sel_by_text('Unavailable correspondent hub', 'SG-H')
            if label == 'Resilience lab':
                out[label]['outage_carried'] = pg.get_by_role('combobox', name='Unavailable hub for this payment').first.input_value()
            if label == 'Message intelligence':
                pg.get_by_role('button', name='Validate & classify').click(); settle()
                out[label]['delay_amount'] = pg.get_by_label('Delay illustration amount (MYR equivalent)').first.input_value()
            if label == 'Executive summary':
                name, data = download('Download current payment case (.md)'); md = data.decode()
                out[label]['case_md'] = {'file': name, 'has_case_id': case_id in md, 'stress_SG-H': 'unavailable hub SG-H' in md}
                name, data = download('⬇ Download executive brief (.md)')
                out[label]['exec_brief'] = {'file': name, 'bytes': len(data), 'worst_hub_line': [l for l in data.decode().splitlines() if 'single-hub' in l][:1]}
        J['pages'] = out; J['risky_head'] = risky
        return J
    step('journey', journey)

    def route_extra():
        nav('Route optimizer'); info = {}
        pg.get_by_role('tab', name='Why this ETA?').click(); settle()
        pg.get_by_role('button', name='Compute local explanation').click(); settle(300)
        info['why_eta_treeshap'] = 'TreeSHAP' in main().inner_text()
        amt = pg.get_by_label('Amount (MYR equivalent)').first; amt.fill('250000'); amt.press('Enter'); settle()
        pg.get_by_role('button', name='Use RM 200,000 (largest supported amount)').click(); settle()
        info['routes_after_cap'] = 'RECOMMENDED ELIGIBLE ROUTE' in main().inner_text().upper()
        amt = pg.get_by_label('Amount (MYR equivalent)').first; amt.fill('99'); amt.press('Enter'); settle()
        info['typed_99_field'] = amt.input_value(); info['typed_99_banner'] = pg.get_by_text('Current payment case').first.inner_text()
        info['typed_99_notice'] = [t for t in ('at least', 'must be', 'minimum') if t in main().inner_text()]
        pg.screenshot(path=f'{OUT}/route_typed_99.png')
        amt.fill('10000'); amt.press('Enter'); settle()
        info['plotly_play_buttons'] = pg.locator('.updatemenu-button').count()
        if info['plotly_play_buttons']:
            pg.locator('.updatemenu-button').first.click(force=True); pg.wait_for_timeout(2000)
            pg.locator('.updatemenu-button').nth(1).click(force=True) if info['plotly_play_buttons'] > 1 else None
        plots = pg.locator('.js-plotly-plot'); info['plots'] = plots.count()
        pg.get_by_role('tab', name='Trade-off view').click(); settle()
        vis = [i for i in range(plots.count()) if plots.nth(i).is_visible()]
        if vis:
            bb = plots.nth(vis[-1]).bounding_box(); pts = pg.locator('.js-plotly-plot .scatterlayer .point')
            plots.nth(vis[-1]).scroll_into_view_if_needed(); pg.wait_for_timeout(500); bb = plots.nth(vis[-1]).bounding_box()
            pb = pts.first.bounding_box() if pts.count() else None
            if pb:
                pg.mouse.move(pb['x'] + pb['width'] / 2, pb['y'] + pb['height'] / 2); pg.wait_for_timeout(800); info['hover_label_shown'] = pg.locator('.hoverlayer .hovertext').count() > 0
            pg.mouse.move(bb['x'] + 80, bb['y'] + 120); pg.mouse.down(); pg.mouse.move(bb['x'] + 260, bb['y'] + 260); pg.mouse.up(); pg.wait_for_timeout(800)
            info['zoom_drag_ok'] = exc_count() == 0
        info['exceptions'] = exc_count(); return info
    pass

    def research():
        nav('Research & benchmarks'); pg.get_by_role('tab', name='Corridor costs (World Bank)').click(); settle()
        return {'note': 'checked before fix: attribution inside collapsed expander', 'attribution_visible': 'Remittance Prices Worldwide' in main().inner_text(), 'cc_by': 'CC BY 4.0' in main().inner_text()}
    step('research attribution', research)

    def responsive():
        out = {}
        for name, (w, h) in {'tablet': (820, 1180), 'mobile': (390, 844)}.items():
            pg.set_viewport_size({'width': w, 'height': h}); pg.wait_for_timeout(2500)
            pg.screenshot(path=f'{OUT}/{name}_overview.png')
            out[name] = {'horizontal_overflow_px': pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"),
                         'main_overflow_px': pg.evaluate("(()=>{const m=document.querySelector('section.main, [data-testid=stMain]'); return m? m.scrollWidth-m.clientWidth : null})()")}
        pg.set_viewport_size({'width': 1440, 'height': 900}); pg.wait_for_timeout(1200)
        pg.mouse.click(700, 5); seq = []
        for _ in range(8):
            pg.keyboard.press('Tab'); seq.append(pg.evaluate("(document.activeElement.getAttribute('aria-label')||document.activeElement.innerText||document.activeElement.tagName).slice(0,30)"))
        out['tab_sequence'] = seq
        return out
    step('responsive and keyboard', responsive)
    b.close()
json.dump(R, open(f'{OUT}/e2e_final_part2.json', 'w'), indent=1, default=str)
print('SUMMARY', sum(s['ok'] for s in R['steps']), '/', len(R['steps']), R['console_errors'][:3], R['page_errors'][:3], R['http_errors'][:3])
