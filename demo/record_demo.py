"""Usage: start the app (streamlit run app.py), then: python demo/record_demo.py demo/build
Needs: pip install playwright && playwright install chromium (or set CHROME to a Chrome binary).
"""
"""Scripted walkthrough of the running FlowBridge app, recorded with Playwright. Writes scene timings to JSON."""
import json, os, sys, time
from playwright.sync_api import sync_playwright
URL = os.environ.get('FLOWBRIDGE_URL', 'http://localhost:8501')
OUT = sys.argv[1] if len(sys.argv) > 1 else 'demo/build'
os.makedirs(OUT, exist_ok=True)
W, H = 1440, 900
scenes = []
with sync_playwright() as p:
    b = p.chromium.launch(**({'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}), args=['--no-sandbox'])
    # Warm-up (not recorded): train models and fill caches on the server.
    warm = b.new_page(viewport={'width': W, 'height': H}); warm.goto(URL, wait_until='networkidle'); warm.wait_for_timeout(30000)
    for name in ['Executive summary', 'Research & benchmarks']:
        warm.get_by_text(name).first.click(); warm.wait_for_timeout(20000)
    warm.close()
    ctx = b.new_context(viewport={'width': W, 'height': H}, record_video_dir=OUT, record_video_size={'width': W, 'height': H})
    pg = ctx.new_page(); t0 = time.time()
    def scene(caption):
        scenes.append({'t': round(time.time() - t0, 2), 'caption': caption})
    def nav(name, wait=6000):
        pg.get_by_text(name).first.click(); pg.wait_for_timeout(wait)
    def scroll(dy, wait=1800):
        pg.mouse.move(900, 500); pg.mouse.wheel(0, dy); pg.wait_for_timeout(wait)
    def tab(name, wait=2500):
        try: pg.get_by_role('tab', name=name).click(); pg.wait_for_timeout(wait)
        except Exception as e: print('tab fail', name, e)
    pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(9000)
    scene('FlowBridge AI — explainable cross-border payment intelligence (simulated data)')
    pg.wait_for_timeout(6000)
    scene('Live map: simulated payments flowing across a fictional 12-market correspondent network')
    pg.wait_for_timeout(5000); scroll(650)
    scene('KPIs, payment-flow Sankey and a searchable transaction explorer'); scroll(700, 3000); scroll(-1400, 800)
    scene('Executive summary: gaps to the G20 targets, key insights and a risk register — all computed')
    nav('Executive summary', 9000)
    pg.wait_for_timeout(5000); scroll(700, 3500); scroll(-700, 600)
    scene('Route optimizer: least-preferred vs recommended route, with 80% prediction intervals')
    nav('Route optimizer', 9000)
    pg.wait_for_timeout(4000); scroll(650, 4500)
    scene('Animated route on the network map'); pg.wait_for_timeout(3000); scroll(500, 1500)
    scene('Uncertainty: conformal intervals show where the ranking is uncertain'); tab('Uncertainty', 3000); pg.wait_for_timeout(2500)
    scene('Why each alternative was not chosen, plus a node-disjoint backup route'); tab('Alternatives & backup', 3000); pg.wait_for_timeout(2500)
    scroll(-2000, 600)
    scene('Resilience lab: Monte Carlo arrival times with fictional operating windows and queues')
    nav('Resilience lab', 12000); scroll(600, 4000); scroll(-600, 500)
    scene('Cascade: losing Singapore’s hub overloads London and cuts India off'); tab('Cascading disruption', 4000); pg.wait_for_timeout(3500)
    scene('Message intelligence: pacs.008.001.08 schema + business-rule validation')
    nav('Message intelligence', 7000)
    try:
        ta = pg.locator('textarea').first; ta.fill(ta.input_value().replace('<EndToEndId>FB-DEMO-0001</EndToEndId>', '')); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(1500)
    except Exception as e: print('ta fail', e)
    scene('A missing end-to-end reference: blocked, classified (FF01) and its predicted delay impact')
    pg.get_by_role('button', name='Validate & classify').click(); pg.wait_for_timeout(4000); pg.wait_for_timeout(4000)
    scene('Anomaly monitor: detection measured against injected, labelled anomalies'); tab('Anomaly monitor', 8000); pg.wait_for_timeout(3500)
    scene('Research: real World Bank corridor costs (CC BY 4.0) next to the simulation and G20 targets')
    nav('Research & benchmarks', 9000); scroll(600, 4000); scroll(-600, 500)
    scene('Conceptual Project Nexus what-if: 24/7 instant links vs correspondent windows (illustrative assumptions)')
    tab('Nexus what-if', 6000); scroll(600, 4500); scroll(-600, 500)
    scene('Model evaluation: calibration, interval coverage and XGBoost / LightGBM comparison')
    nav('Model evaluation', 7000)
    tab('Probability calibration', 3000); pg.wait_for_timeout(4500)
    scene('Simulation only · fictional institutions · not a payment service'); pg.wait_for_timeout(3500)
    total = round(time.time() - t0, 2)
    ctx.close(); b.close()
json.dump({'scenes': scenes, 'total': total}, open(os.path.join(OUT, 'scenes.json'), 'w'), indent=1)
print('recorded', total, 's,', len(scenes), 'scenes')
