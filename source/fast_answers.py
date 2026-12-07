"""Deterministic, read-only answers grounded in the serving release.
No external service, private audit folder or fabricated telemetry is required.
"""
from collections import Counter
from functools import lru_cache
import json
import math
import re
from pathlib import Path
import pandas as pd

METHOD = ('Normal-behaviour models estimate expected power, rotor speed and component temperatures from operating conditions. '
          'Residual = measured minus expected. Each residual is centred and scaled using robust calibration statistics. '
          'The mean absolute standardized residual is smoothed causally over an exponential window (span 36 ten-minute records; minimum six records). '
          'Missing or ineligible intervals break smoothing. Amber and red thresholds are calibrated separately per turbine at the 99th and 99.5th percentiles; red requires six consecutive exceedances. '
          'A deviation is evidence for investigation, not a confirmed mechanical failure.')
OVERVIEW = ('Kelmarsh is an exploratory historical digital twin of six wind turbines in England, using real ten-minute records from 2016–2024. '
            'It compares measured operation with normal-behaviour predictions, flags persistent deviations, replays recorded events and provides a three-dimensional inspection and hypothetical engineering simulator. '
            'The 2023–2024 period is held out. Weather and solar position are separate from historical turbine telemetry.')

def normalize(q):
    return ' '.join(re.findall(r'[a-z0-9]+', q.lower()))

@lru_cache(maxsize=32)
def _table(path, stamp, size):
    return json.loads(pd.read_csv(path).to_json(orient='records', double_precision=8))

def table(release, name):
    p = Path(release)/name
    try:
        st=p.stat()
        return _table(str(p),st.st_mtime_ns,st.st_size)
    except (OSError, ValueError, pd.errors.ParserError):
        return []

def read(release,name):
    try: return json.loads((Path(release)/name).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): return {}

def num(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)

def fmt(v, digits=2):
    return f'{v:.{digits}f}' if num(v) else 'unavailable'

def mean(rows,key):
    vals=[r[key] for r in rows if num(r.get(key))]
    return sum(vals)/len(vals) if vals else None

def metrics(release):
    rows=table(release,'model_metrics.csv')
    if not rows: return None
    selected=[r for r in rows if r.get('partition')=='validation' and r.get('selected') is True]
    winners=Counter(r['model'] for r in selected if r.get('model'))
    test=[r for r in rows if r.get('partition')=='test' and r.get('target')=='power']
    val=[r for r in rows if r.get('partition')=='validation' and r.get('target')=='power' and r.get('pitch') is True]
    by={m:mean([r for r in val if r.get('model')==m],'mean_absolute_error') for m in ('gradient boosting','binned power curve','neural network')}
    text=('Validation-selected models across turbine/target combinations: '+', '.join(f'{k}: {v}' for k,v in winners.most_common())+'. ' if winners else '')
    text+='Held-out power prediction, unweighted mean across '+str(len(test))+' turbine rows: R² '+fmt(mean(test,'coefficient_of_determination'),4)+', MAE '+fmt(mean(test,'mean_absolute_error'))+' kW. '
    text+='Validation power MAE (pitch-inclusive configurations): '+', '.join(f'{k}: {fmt(v)} kW' for k,v in by.items())+'. Model choice is based on validation error, not the held-out test.'
    return text

def warnings(release):
    rows=table(release,'evaluation.csv'); events=table(release,'failures.csv')
    if not rows: return None
    total=sum(r.get('eligible_failures') or 0 for r in rows); caught=sum(r.get('detected_failures') or 0 for r in rows)
    unassess=sum(r.get('unassessable_failures') or 0 for r in rows)
    false=sum(r.get('false_alarm_episodes') or 0 for r in rows)
    leads=[r['lead_days'] for r in events if r.get('detected') is True and num(r.get('lead_days'))]
    return (f'{caught} of {total} assessable candidate events detected'+(f' ({caught/total:.2%})' if total else '')+f'; {unassess} unassessable events and {false} unmatched alarm episodes. '+(f'Mean lead time among detected events: {sum(leads)/len(leads):.2f} days; longest {max(leads):.2f} days. ' if leads else 'Lead times unavailable. ')+'These are recorded candidate events, not independently verified physical failures.')

def row_for(rows,turbine):
    return next((r for r in rows if r.get('turbine')==turbine),{})

def score(release,rows,turbine,time):
    r=row_for(rows,turbine); th=read(release,'thresholds.json').get(str(turbine),{})
    if not num(r.get('score')): return f'Turbine {turbine}: no eligible calibrated score is available for this selected historical interval. '+METHOD
    parts=sorted([(k.removeprefix('contribution_').replace('_',' '),v) for k,v in r.items() if k.startswith('contribution_') and num(v)],key=lambda x:x[1],reverse=True)
    text=f'Turbine {turbine} at {time}: score {fmt(r["score"])}, recorded health state {r.get("health","unavailable")}. Amber threshold {fmt(th.get("amber"))}; red threshold {fmt(th.get("red"))}. '
    if parts: text+='Largest smoothed contributions: '+', '.join(f'{k} {fmt(v)}' for k,v in parts[:3])+'. '
    return text+'The score measures model deviations, not a probability of failure. '+METHOD

def fleet(rows,time):
    if not rows: return 'No historical turbine readings are available for the selected interval.'
    lines=[]; power=[]
    for r in sorted(rows,key=lambda r:r.get('turbine',0)):
        p=r.get('power'); power.extend([p] if num(p) else [])
        lines.append(f'Turbine {r.get("turbine")}: {fmt(p,1)} kW, wind {fmt(r.get("wind_speed"),1)} m/s, score {fmt(r.get("score"))}, state {r.get("health","unavailable")}')
    return f'Historical interval {time}. Measured output across {len(power)} available turbines: {fmt(sum(power),1) if power else "unavailable"} kW. '+'; '.join(lines)+'. Missing readings are not zero. Differences in power do not establish efficiency without comparable conditions.'

def answer(question,release,rows,turbine,time):
    """Return (answer, source names) only for recognized documented intents."""
    q=normalize(question)
    if q in {'hello','hi','hey','helo','good morning','good evening'}:
        return 'Hello! Ask me about the project, its creator, turbine measurements, model results, early warnings or anomaly detection.', ['project assistant help']
    if q in {'tell me about this','tell me about this project','tell me about the project','what is this project','what is kelmarsh','what is kelmarsh digital twin','explain this project','project overview','what is this','what does this project do','what is this about','what is the project about','tell me more about this project'}:
        return OVERVIEW,['manifest.json','project methodology']
    if re.fullmatch(r'(?:explain|what is|what does|how does|how do|how is) (?:the )?(?:anomaly detection|anomaly scoring|residuals?|anomaly score)(?: work| works| calculated| mean| means| in this project)?',q) or q in {'explain how anomaly detection works','how anomaly detection works','how does anomaly detection work','how is the anomaly score calculated'}:
        return METHOD,['source/model_training.py']
    if q in {'explain this score','explain the selected turbine s anomaly score','explain the selected turbine anomaly score','why is this turbine flagged','why is this turbine abnormal','explain the score','what is this score','explain this turbine s score'}:
        return score(release,rows,turbine,time),['selected historical frame','thresholds.json','source/model_training.py']
    if q in {'best model','which model performed best','which model performed best and why','which machine learning model performed best','which machine learning model performed best and why','model accuracy','model performance','what are the model results','what is the model accuracy','how accurate is the model','what are the results','what is the r2','what is the mae'}:
        return metrics(release) or 'Model metrics are not present in this serving release.',['model_metrics.csv'] if table(release,'model_metrics.csv') else []
    if q in {'early warnings','explain early warnings','how many candidate failures were detected','how many failures were detected','how many events were detected','what is the warning lead time','what is the false alarm rate','how well did fault detection work','what is the detection rate','summarise the early warning results and limitations','summarize the early warning results and limitations'}:
        return warnings(release) or 'Event evaluation is not present in this serving release.',['evaluation.csv','failures.csv'] if table(release,'evaluation.csv') else []
    sensor_match=re.fullmatch(r'(?:what is|show|give me|tell me) (?:the )?(?:selected turbine s |selected turbine |current )?(power|electrical power|rotor speed|wind speed|wind direction|ambient temperature|gearbox oil temperature|generator bearing temperature|generator stator temperature|blade pitch a|blade pitch b|blade pitch c)',q)
    if sensor_match:
        name=sensor_match[1]; key={'electrical power':'power','blade pitch a':'pitch_a','blade pitch b':'pitch_b','blade pitch c':'pitch_c'}.get(name,name.replace(' ','_'))
        unit={'power':'kW','rotor_speed':'rpm','wind_speed':'m/s','wind_direction':'degrees','pitch_a':'degrees','pitch_b':'degrees','pitch_c':'degrees'}.get(key,'degrees Celsius')
        r=row_for(rows,turbine)
        if not num(r.get(key)): return f'Turbine {turbine}: {name} unavailable for the selected historical interval.',['selected historical frame']
        text=f'Turbine {turbine} at {time}: measured {name} {fmt(r[key])} {unit}. '
        if num(r.get('expected_'+key)): text+=f'Expected {fmt(r["expected_"+key])} {unit}. '
        if num(r.get('residual_'+key)): text+=f'Residual {fmt(r["residual_"+key])} {unit}. '
        return text+'Historical, not live telemetry.',['selected historical frame']
    if q in {'compare turbines','compare the six turbines','compare all turbines','compare all six turbines','fleet comparison','what is the farm output','what is the current power output','what is the total power output'}:
        return fleet(rows,time),['selected historical frame']
    if q in {'data audit','explain the data audit','what is the data audit','what data did you use','what dataset did you use','where is the data from','what is the dataset','what is the data source','explain the data audit and reconstruction defects'}:
        m=read(release,'manifest.json'); a=read(release,'audit_status.json')
        text=f'Dataset: {m.get("dataset","not listed in the serving manifest")}. Measurement source: {m.get("measurement_source","not listed")}. The audit checks duplicate timestamps, gaps, conflicting copies, units, signal mappings and event intervals before modelling. '
        if a: text+=f'Audit record reports {a.get("completed_turbine_years","unknown")} completed turbine-years and {a.get("error_count","unknown")} execution errors. '
        else: text+='Detailed audit counts are not included in this public serving copy. '
        return text+'Source review and event labels remain subject to the documented limitations.',['manifest.json','audit_status.json'] if a else ['manifest.json','project audit methodology']
    if q in {'what are the limitations','what are the limitations of this project','limitations','what are the project limitations'}:
        return ('Historical replay is not live turbine monitoring; candidate events are not confirmed mechanical failures. The wind direction and vertical alignment conventions are provisional. Wake and control simulations are simplified, uncalibrated estimates. Terrain is measured where available; scenery is illustrative unless verified imagery is installed. Remaining useful life is not supported without verified component histories. Sequence modelling and independent physical failure validation are not claimed complete.'),['manifest.json','engineering methodology']
    return None


def compact_context(question,release,rows,turbine,time):
    """Small question-specific evidence, never a raw dump of all model rows."""
    q=normalize(question); items=[]
    def add(name,text):
        if text: items.append((name,text))
    selected=row_for(rows,turbine)
    if any(w in q for w in ('score','anomal','residual','temperature','turbine','power','rotor','wind','bearing','pitch','yaw')):
        keys=['turbine','power','rotor_speed','wind_speed','wind_direction','ambient_temperature','score','health','alarm','eligible','pitch_a','pitch_b','pitch_c']
        keys += [k for k in selected if k.startswith(('expected_','residual_','contribution_')) or 'temperature' in k]
        add('selected historical frame',json.dumps({'time':time,'row':{k:selected[k] for k in dict.fromkeys(keys) if k in selected}},ensure_ascii=False))
        add('thresholds.json',json.dumps(read(release,'thresholds.json').get(str(turbine),{})))
    if any(w in q for w in ('model','accuracy','prediction','mae','r2','train','validation','compare','perform')): add('model_metrics.csv',metrics(release))
    if any(w in q for w in ('fail','event','warning','alarm','detect','lead')): add('evaluation.csv and failures.csv',warnings(release))
    if any(w in q for w in ('anomal','score','residual','threshold','alarm')): add('source/model_training.py',METHOD)
    if any(w in q for w in ('wake','yaw','pitch','scenario','weather','life','simulat','terrain')): add('engineering methodology','Jensen/Park wake model and generic cubic/cosine-cubed scenarios are uncalibrated approximations. Weather is a model estimate, not farm telemetry. Measured terrain is reduced for display; orientation and vertical alignment provisional. No verified remaining useful life estimate.')
    m=read(release,'manifest.json'); add('manifest.json',json.dumps({k:m[k] for k in ('dataset','test_start','measurement_source','sequence_enabled','provenance','operating_state_basis') if k in m}))
    if any(w in q for w in ('audit','data','duplicate','reconstruct','coverage')):
        result=answer('data audit',release,rows,turbine,time)
        add('audit methodology and manifest',result[0])
    add('project overview',OVERVIEW)
    text=[]; used=0; sources=[]
    for name,value in items:
        part=f'SOURCE: {name}\n{value}'
        if len(part)+used>4500: continue
        text.append(part); sources.append(name); used+=len(part)+2
    return '\n\n'.join(text),sources
