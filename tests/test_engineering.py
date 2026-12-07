"""Engineering checks use artificial cases, not claimed field results."""
import pytest
from source.engineering import circle_overlap, jensen, fleet, scenario, command
from fastapi.testclient import TestClient
import app as application

def test_overlap():
    assert circle_overlap(50,46,0)==1
    assert circle_overlap(50,46,100)==0
    assert 0<circle_overlap(50,46,50)<1

def test_wake():
    points=[dict(turbine=i,x=x,z=0,elevation=0,hub_height=78.5) for i,x in [(1,0),(2,300),(3,600)]]
    result=jensen(points,10,270,active={1}); by={r['turbine']:r for r in result['turbines']}
    assert by[1]['speed_ms']==10
    assert 0<by[2]['speed_ms']<by[3]['speed_ms']<10
    assert jensen(points,10,90,active={3})['turbines'][0]['speed_ms']<10
    assert jensen(points,10,270,active=set())['pairs']==[]
    with pytest.raises(ValueError): jensen(points,9,270,ct=1.5)

def test_fleet():
    data=fleet([{'turbine':1,'power':600,'expected_power':900,'eligible':True,'nacelle_direction':2,'wind_direction':358}]); assert data['coverage']==1 and data['observed_kw']==600
    assert data['turbines'][0]['shortfall_kwh']==50 and data['turbines'][0]['yaw_proxy_deg']==4
    assert data['turbines'][1]['power_kw'] is None and fleet([])['observed_kw'] is None
    assert fleet([{'turbine':1,'power':600,'expected_power':900,'eligible':False}])['turbines'][0]['shortfall_kwh'] is None

def test_scenario():
    assert scenario(2,0,0)['power_kw']==scenario(25,0,0)['power_kw']==0
    assert scenario(15,0,0)['power_kw']==2050
    assert scenario(9,20,20)['power_kw']<scenario(9,0,0)['power_kw']
    assert scenario(9,0,30)['power_kw']==scenario(9,0,-30)['power_kw']
    with pytest.raises(ValueError): scenario(9,-1,0)

def test_commands():
    assert command('Show turbine four')['turbine']==4
    assert command('Show me the most significant gearbox anomaly for turbine four')['type']=='gearbox'
    assert command('replay 2023-01-02 12:10 UTC')['time']=='2023-01-02T12:10:00+00:00'
    assert command('replay 2023-02-30') is None
    assert command('replay 2026-01-01') is None
    assert command('execute arbitrary code') is None
    assert command('generate maintenance report')['type']=='report'

def test_weather_error(monkeypatch):
    def fail(): raise OSError('offline')
    monkeypatch.setattr(application.engineering,'current_weather',fail)
    assert TestClient(application.app).get('/api/weather').status_code==503

def test_routes(monkeypatch,tmp_path):
    monkeypatch.setattr(application,'RELEASE',tmp_path)
    client=TestClient(application.app)
    assert client.get('/api/engineering/scenario?speed=9&pitch=0&yaw=0').status_code==200
    assert client.get('/api/engineering/scenario?speed=9&pitch=100&yaw=0').status_code==422
    assert client.get('/api/engineering/fleet?time=2023-01-01T00:00:00Z').status_code==503
    assert client.post('/api/engineering/command',json={'question':'show turbine 5'}).json()['action']['turbine']==5

def test_weather_success(monkeypatch):
    monkeypatch.setattr(application.engineering,'current_weather',lambda:{'current':{'time':'2026-01-01T00:00','temperature_2m':2},'source':'test'})
    assert TestClient(application.app).get('/api/weather').json()['current']['temperature_2m']==2

def test_printable_report_escapes_event_text(monkeypatch):
    monkeypatch.setattr(application,'frame',lambda t:{'time':t,'rows':[{'turbine':1,'power':100,'health':'green'}]})
    monkeypatch.setattr(application,'events',lambda *a,**k:[{'start':'2023-01-01','category':'fault','description':'<script>alert(1)</script>'}])
    c=TestClient(application.app)
    r=c.get('/api/engineering/report?time=2023-01-01T00:00:00Z&turbine=1&format=html')
    assert r.status_code==200 and '&lt;script&gt;' in r.text and '<script>' not in r.text
    assert 'Richard Wanjala Okello' in r.text
    assert c.get('/api/engineering/report?time=2023-01-01T00:00:00Z&turbine=1').json()['measurement']['power']==100

def test_research_unavailable_without_manifest(monkeypatch,tmp_path):
    monkeypatch.setattr(application,'ROOT',tmp_path);monkeypatch.setattr(application,'RELEASE',tmp_path/'release')
    assert TestClient(application.app).get('/api/engineering/research').json()['available'] is False
