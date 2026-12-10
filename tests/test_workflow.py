"""Payment case persistence and stale-output regression tests through Streamlit sessions."""
from pathlib import Path
from datetime import date
from streamlit.testing.v1 import AppTest

APP=str(Path(__file__).resolve().parents[1]/'app.py')
def app(page):
    at=AppTest.from_file(APP,default_timeout=180)
    at.session_state['_payment']=dict(source='MY',dest='DE',amount=12300.,date=date(2025,3,4),hour=11,minute=17,issue='none',transaction=None)
    at.run(); at.sidebar.selectbox[0].set_value(4000)
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception
    return at

def test_case_and_priorities_persist_across_pages():
    at=app('🧭  Route optimizer')
    at.number_input(key='routeamount').set_value(32100.).run()
    at.slider(key='routehour').set_value(16).run()
    at.slider(key='routespeed').set_value(80).run()
    at.sidebar.radio[0].set_value('⚡  Scenario lab').run()
    assert at.number_input(key='scenarioamount').value==32100.
    assert at.slider(key='scenariohour').value==16
    assert at.number_input(key='scenariominute').value==17
    assert at.slider(key='scenariospeed').value==80
    at.slider(key='scenario_load').set_value(1.8).run()
    at.selectbox(key='scenario_outage').set_value('SG-H').run()
    at.sidebar.radio[0].set_value('🛡️  Resilience lab').run()
    assert at.number_input(key='mcamount').value==32100.
    assert at.slider(key='mchour').value==16
    assert at.slider(key='mc_load').value==1.8
    at.sidebar.radio[0].set_value('⚡  Scenario lab').run()
    assert at.slider(key='scenario_load').value==1.8
    assert at.selectbox(key='scenario_outage').value=='SG-H'
    at.sidebar.radio[0].set_value('🧭  Route optimizer').run()
    assert at.number_input(key='routeamount').value==32100.
    assert not at.exception

def test_xml_edit_invalidates_analysis():
    at=app('🧾  Message intelligence')
    [b for b in at.button if b.label=='Validate & classify'][0].click().run()
    assert any('>Pass<' in m.value for m in at.markdown)
    at.text_area[0].set_value(at.text_area[0].value.replace('10000.00','-5')).run()
    assert not any('>Pass<' in m.value for m in at.markdown)
    assert any('current XML' in i.value for i in at.info)
    [b for b in at.button if b.label=='Validate & classify'][0].click().run()
    assert any('>Blocked<' in m.value for m in at.markdown)

def test_no_route_due_to_liquidity_has_clear_empty_state():
    at=app('🧭  Route optimizer')
    at.selectbox(key='routesource').set_value('IN').run()
    at.number_input(key='routeamount').set_value(250000.).run()
    assert not at.exception and any('No eligible route' in e.value for e in at.error)

def test_overview_investigation_sets_case():
    at=app('🌐  Overview')
    selected=at.selectbox(key='selected_case').value
    [b for b in at.button if b.label=='Investigate selected payment'][0].click().run()
    assert at.session_state['_payment']['transaction']==selected
    assert at.sidebar.radio[0].value=='🕸️  Network intelligence'
    assert not at.exception
