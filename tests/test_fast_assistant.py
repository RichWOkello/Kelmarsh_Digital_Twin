import json
import threading
import pytest
from source import fast_answers as f, project_assistant as pa
from scripts import serve_public_demo as gateway

@pytest.fixture
def release(tmp_path):
    (tmp_path/'model_metrics.csv').write_text('turbine,target,model,pitch,partition,selected,mean_absolute_error,coefficient_of_determination\n1,power,gradient boosting,True,validation,True,42,0.98\n1,power,binned power curve,True,validation,False,60,0.96\n1,power,,True,test,,43,0.99\n')
    (tmp_path/'evaluation.csv').write_text('eligible_failures,detected_failures,unassessable_failures,false_alarm_episodes\n5,2,1,3\n')
    (tmp_path/'failures.csv').write_text('detected,lead_days\nTrue,10\nTrue,20\nFalse,\n')
    (tmp_path/'thresholds.json').write_text(json.dumps({'1':{'amber':2,'red':3}}))
    return tmp_path

def test_creator_short_question():
    assert 'Richard Wanjala Okello' in pa.creator_answer('who did it')

def test_model_calculated(release):
    a,s=f.answer('Which machine learning model performed best?',release,[],1,None)
    assert '43.00 kW' in a and 'gradient boosting: 1' in a and 'model_metrics.csv' in s

def test_early_warnings(release):
    a,_=f.answer('Early warnings',release,[],1,None)
    assert '2 of 5' in a and '15.00 days' in a and '1 unassessable' in a

def test_anomaly_direct(release):
    a,_=f.answer('Explain how anomaly detection works',release,[],1,None)
    assert 'six consecutive' in a and 'not a confirmed' in a

def test_frame_score(release):
    a,_=f.answer('Explain this score',release,[{'turbine':1,'score':.72,'health':'green','contribution_power':.5}],1,'2023-01-01')
    assert '0.72' in a and '2.00' in a and 'power 0.50' in a

def test_missing_score(release):
    a,_=f.answer('Explain this score',release,[],1,None)
    assert 'no eligible' in a

def test_fleet_missing_not_zero(release):
    a,_=f.answer('Compare the six turbines',release,[{'turbine':1,'power':10},{'turbine':2,'power':None}],1,'2023-01-01')
    assert '1 available' in a and '10.0 kW' in a and 'unavailable' in a

def test_unknown_not_misclassified(release):
    assert f.answer('What was the exact cause of a gearbox breakdown in 2024?',release,[],1,None) is None

def test_compact_bounded(release):
    a,s=f.compact_context('Why is turbine 1 power unusual?',release,[{'turbine':1,'power':10,'residual_power':-3,'secret':'not needed'}],1,'2023')
    assert 'residual_power' in a and 'secret' not in a and len(a)<=4500

def test_llama_request_small(monkeypatch):
    def fake(path,payload,timeout):
        assert timeout==22 and payload['options']['num_ctx']==4096 and payload['options']['num_predict']==128
        assert payload['keep_alive']=='20m'
        return {'message':{'content':'Test response'}}
    monkeypatch.setattr(pa,'local_request',fake)
    assert pa.ask('q','x'*10000,[])=='Test response'

def test_model_lock(monkeypatch):
    entered=threading.Event(); finish=threading.Event(); out=[]
    def fake(*args,**kwargs):
        entered.set(); finish.wait(3); return {'message':{'content':'done'}}
    monkeypatch.setattr(pa,'local_request',fake)
    t=threading.Thread(target=lambda:out.append(pa.ask('q','e',[]))); t.start()
    try:
        assert entered.wait(1)
        with pytest.raises(RuntimeError,match='occupied'): pa.ask('q','e',[])
    finally:
        finish.set(); t.join(3)
    assert out==['done']

def test_refresh_code_keeps_release(monkeypatch,tmp_path):
    root=tmp_path/'original'; dst=tmp_path/'demo'; root.mkdir(); dst.mkdir(); (dst/'.prepared').write_text('ok'); (dst/'public').mkdir(); (dst/'public'/'data').write_text('untouched')
    for name in ('app.py','source/project_assistant.py','source/fast_answers.py','source/github_profile.py','digital_twin/main.js','digital_twin/index.html'):
        p=root/name; p.parent.mkdir(exist_ok=True); p.write_text('new')
        p=dst/name; p.parent.mkdir(exist_ok=True); p.write_text('old')
    monkeypatch.setattr(gateway,'ROOT',root); monkeypatch.setattr(gateway,'DEST',dst)
    gateway.refresh_code()
    assert (dst/'source/fast_answers.py').read_text()=='new' and (dst/'public/data').read_text()=='untouched'


def test_exact_dashboard_shortcuts(release):
    assert '2 of 5' in f.answer('Summarise the early warning results and limitations.',release,[],1,None)[0]
    assert 'audit checks' in f.answer('Explain the data audit and reconstruction defects.',release,[],1,None)[0]


def test_inference_deadline_keeps_lock_until_worker_finishes(monkeypatch):
    entered=threading.Event(); finish=threading.Event()
    def fake(*args,**kwargs):
        entered.set(); finish.wait(2); return {'message':{'content':'done'}}
    monkeypatch.setattr(pa,'local_request',fake)
    monkeypatch.setattr(pa,'INFERENCE_DEADLINE',.04)
    try:
        with pytest.raises(RuntimeError,match='did not finish'): pa.ask('q','e',[])
        assert entered.is_set()
        with pytest.raises(RuntimeError,match='occupied'): pa.ask('q','e',[])
    finally:
        finish.set()
        # Wait only for this synthetic worker to release the semaphore.
        assert pa._INFERENCE.acquire(timeout=2)
        pa._INFERENCE.release()


def test_sensor_lookup(release):
    a,s=f.answer('What is the electrical power?',release,[{'turbine':1,'power':123,'expected_power':130,'residual_power':-7}],1,'2023-01-01')
    assert '123.00 kW' in a and '130.00 kW' in a and '-7.00 kW' in a and 'Historical' in a
