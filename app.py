"""Serve the reduced, reviewed Kelmarsh release and interactive browser application."""
from functools import lru_cache
from pathlib import Path
from io import StringIO
import json,os,re
import numpy as np
import pandas as pd
import joblib
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from source.features import normalize,INPUTS
from source.model_training import residuals,predict_model
from source.terrain_overlay import load_geometry
from source.aerial_texture import aerial_metadata

ROOT=Path(__file__).resolve().parent
RELEASE=Path(os.environ.get('KELMARSH_RELEASE',ROOT/'public/release'))
app=FastAPI(title='Kelmarsh Wind Farm Digital Twin')
app.mount('/assets',StaticFiles(directory=ROOT/'digital_twin'),name='assets')

def read_json(name): return json.loads((RELEASE/name).read_text(encoding='utf-8-sig'))
def ready(): return (RELEASE/'manifest.json').is_file()
def require():
    if not ready(): raise HTTPException(503,'No reviewed real-data release. Complete the build instructions.')

def records(frame): return json.loads(frame.to_json(orient='records',date_format='iso',double_precision=8))
@lru_cache(maxsize=3)
def month_data(month):
    if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',month): raise HTTPException(400,'Invalid month')
    path=RELEASE/'months'/f'{month}.csv.gz'
    if not path.exists(): return pd.DataFrame(columns=['timestamp','turbine'])
    df=pd.read_csv(path,low_memory=False); df.timestamp=pd.to_datetime(df.timestamp,utc=True,format='mixed'); return df
@lru_cache(maxsize=1)
def bundles():
    require(); return joblib.load(RELEASE/'models.joblib')  # trusted release only; never uploaded models
@lru_cache(maxsize=1)
def event_data():
    require(); df=pd.read_csv(RELEASE/'events.csv.gz'); df.start=pd.to_datetime(df.start,utc=True,format='mixed'); df.end=pd.to_datetime(df.end,utc=True,format='mixed'); return df

def timestamp(value):
    try:
        t=pd.Timestamp(value)
        if t.tzinfo is None: raise ValueError('timezone missing')
        return t.tz_convert('UTC').floor('10min')
    except Exception: raise HTTPException(400,'Use an explicit time zone and valid timestamp')

@app.get('/')
def home(): return FileResponse(ROOT/'digital_twin/index.html')
@app.get('/api/status')
def status():
    if not ready(): return {'ready':False,'reason':'Not yet measured: original data must be downloaded, audited and reviewed. No invented turbine positions or readings are displayed.'}
    return {'ready':True,**read_json('manifest.json')}
@app.get('/api/geometry')
def geometry():
    require()
    try:
        result = load_geometry(RELEASE)
        try:
            result['aerial'] = aerial_metadata(RELEASE, result)
        except (ValueError, KeyError, OSError, TypeError) as error:
            result['aerial_warning'] = str(error)
        return result
    except (ValueError, KeyError, OSError, TypeError) as error:
        raise HTTPException(422, 'Terrain or geometry validation failed: ' + str(error)) from error
@app.get('/api/aerial-texture')
def aerial_texture():
    require()
    try:
        record = aerial_metadata(RELEASE, load_geometry(RELEASE))
    except (ValueError, KeyError, OSError, TypeError) as error:
        raise HTTPException(422, str(error)) from error
    if not record:
        raise HTTPException(404, 'No verified aerial image installed')
    return FileResponse(RELEASE / ('aerial_' + record['image_sha256'] + '.png'), media_type='image/png', headers={'Cache-Control': 'no-store'})

@app.get('/api/frame')
def frame(time:str):
    require(); t=timestamp(time); df=month_data(t.strftime('%Y-%m'))
    if df.empty: return {'time':str(t),'rows':[]}
    return {'time':str(t),'rows':records(df.loc[df.timestamp.eq(t)])}
@app.get('/api/series')
def series(turbine:int,time:str,days:int=7):
    require(); t=timestamp(time); days=min(max(days,1),30); start=t-pd.Timedelta(days=days); periods=pd.period_range(start.tz_localize(None),t.tz_localize(None),freq='M')
    parts=[month_data(str(m)) for m in periods]; df=pd.concat(parts,ignore_index=True)
    if df.empty: return []
    return records(df[(df.turbine==turbine)&(df.timestamp>=start)&(df.timestamp<=t)])
@app.get('/api/events')
def events(time:str,days:int=30,turbine:int=0):
    require(); t=timestamp(time); days=min(max(days,1),366); start=t-pd.Timedelta(days=days); end=t+pd.Timedelta(days=days); df=event_data(); mask=(df.end>=start)&(df.start<=end)
    if turbine: mask &= df.turbine.eq(turbine)
    return records(df[mask])
@app.get('/api/results')
def results():
    require(); return {name:records(pd.read_csv(RELEASE/f'{name}.csv')) for name in ['evaluation','model_metrics','failures']}
@app.get('/api/surface')
def surface(turbine:int,time:str):
    require(); b=bundles().get(turbine)
    if b is None: raise HTTPException(404,'No such turbine')
    t=timestamp(time); df=month_data(t.strftime('%Y-%m')); row=df[(df.turbine==turbine)&(df.timestamp==t)]
    if row.empty or row[INPUTS].isna().any(axis=None): raise HTTPException(422,'Selected interval lacks complete reference conditions')
    r=row.iloc[0]; x=np.linspace(0,25,51); y=np.arange(0,361,15); xx,yy=np.meshgrid(x,y)
    grid=pd.DataFrame({'wind_speed':xx.ravel(),'wind_direction':yy.ravel(),'ambient_temperature':r.ambient_temperature,'pitch_a':r.pitch_a})
    model=b['models']['power']; prediction=predict_model(model['model'],grid,model['pitch']).to_numpy().reshape(xx.shape)
    # Mask outside observed local support in the selected month rather than presenting a guaranteed physical curve.
    observed=df[df.turbine.eq(turbine)&df.eligible.eq(True)][['wind_speed','wind_direction','power']].dropna()
    from scipy.spatial import cKDTree
    if len(observed):
        def coords(speed,direction):
            a=np.deg2rad(direction); return np.column_stack([speed/2,np.sin(a)*2,np.cos(a)*2])
        distances,_=cKDTree(coords(observed.wind_speed,observed.wind_direction)).query(coords(xx.ravel(),yy.ravel()))
        prediction[distances.reshape(xx.shape)>1]=np.nan
    else: prediction[:]=np.nan
    return {'wind_speed':x.tolist(),'wind_direction':y.tolist(),'power':json.loads(pd.DataFrame(prediction).to_json(orient='values')),'ambient_temperature':float(r.ambient_temperature),'pitch':float(r.pitch_a),'model':model['name'],'observation':records(row[['wind_speed','wind_direction','power']])[0]}
@app.post('/api/upload')
async def upload(request:Request):
    require(); raw=await request.body()
    if len(raw)>5_000_000: raise HTTPException(413,'Maximum file size five megabytes')
    try:
        frame=pd.read_csv(StringIO(raw.decode('utf-8-sig'))); frame.columns=frame.columns.str.strip()
        if len(frame)>5000 or not len(frame): raise ValueError('Use one to five thousand rows')
        if not {'timestamp','turbine'}<=set(frame): raise ValueError('Include timestamp and turbine columns, plus reviewed original signal headers')
        frame.turbine=pd.to_numeric(frame.turbine,errors='raise'); times=pd.to_datetime(frame.timestamp,utc=True,format='mixed',errors='raise')
        if not frame.timestamp.astype(str).str.contains(r'(?:Z|[+-]\d\d:?\d\d)$',regex=True).all(): raise ValueError('Explicit time zones are required')
        if (times!=times.dt.floor('10min')).any(): raise ValueError('Ten-minute grid required')
        frame.timestamp=times
        if frame.duplicated(['timestamp','turbine']).any(): raise ValueError('Duplicate turbine timestamps')
        output=[]
        for turbine,part in frame.groupby('turbine'):
            if turbine not in bundles(): raise ValueError('Unknown turbine')
            b=bundles()[turbine]; part=part.set_index('timestamp').sort_index(); f=normalize(part,b['sources']); f=residuals(f,b['models']); evidence=[]
            for name,scale in b['scale'].items():
                col='standardized_'+name; f[col]=(f['residual_'+name]-scale['center'])/scale['scale']; evidence.append(col)
            f['instant_score']=f[evidence].abs().mean(axis=1,skipna=False); f['turbine']=int(turbine); f['health']='grey'; f['state']='unknown'; output.extend(records(f.reset_index()))
        return {'rows':output,'notice':'Preliminary instantaneous residuals only. Operating state, peer context and persistent alarms are not verified for uploads.'}
    except (ValueError,KeyError,UnicodeError,pd.errors.ParserError) as e: raise HTTPException(422,str(e))

@app.get('/api/event-index')
def event_index():
    require(); df=event_data(); return records(df[['turbine','start','category']])

# The assistant is optional and cannot write to the trained release.
from pydantic import BaseModel, Field
from source import project_assistant


class AssistantMessage(BaseModel):
    role: str
    content: str = Field(max_length=3000)


class AssistantRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    turbine: int = Field(default=1, ge=1, le=6)
    time: str | None = Field(default=None, max_length=60)
    history: list[AssistantMessage] = Field(default_factory=list, max_length=4)


from source import github_profile

@app.get('/api/github-profile')
def public_github_profile():
    return github_profile.snapshot()


@app.post('/api/assistant')
def assistant(request: AssistantRequest):
    """Answer from local release evidence and the selected historical interval."""
    # One HTTP request for validated navigation or evidence-based chat.
    action = engineering.command(request.question)
    if action:
        return engineering_command(request)
    direct = project_assistant.creator_answer(request.question)
    if direct is not None:
        return {'answer': direct, 'sources': ['project creator profile'],
                'model': 'Verified project profile (no model inference)', 'historical_time': request.time}
    from source import fast_answers
    selected_rows = []
    q = fast_answers.normalize(request.question)
    # Most questions do not need month files or the events table.
    direct = fast_answers.answer(request.question, RELEASE, [], request.turbine, request.time)
    needs_frame = any(word in q for word in ('score', 'turbine', 'fleet', 'power', 'rotor', 'temperature', 'bearing', 'wind', 'pitch', 'yaw', 'residual'))
    if direct is not None and 'selected historical frame' not in direct[1]:
        return {'answer': direct[0], 'sources': direct[1], 'model': 'Project evidence (no model inference)', 'historical_time': request.time}
    if (needs_frame or (direct is not None and 'selected historical frame' in direct[1])) and ready() and request.time:
        selected_rows = frame(request.time)['rows']
    direct = fast_answers.answer(request.question, RELEASE, selected_rows, request.turbine, request.time)
    if direct is not None:
        return {'answer': direct[0], 'sources': direct[1], 'model': 'Project evidence (no model inference)', 'historical_time': request.time}
    evidence, sources = fast_answers.compact_context(request.question, RELEASE, selected_rows, request.turbine, request.time)
    try:
        answer = project_assistant.ask(request.question, evidence, [item.model_dump() for item in request.history])
    except RuntimeError as error:
        # Explicit degraded service, not a fabricated model answer.
        fallback = 'The language model could not complete this question: ' + str(error) + ' Try a specific documented question such as "Best model", "Early warnings", "Data audit", "Compare the six turbines" or "Explain how anomaly detection works". These use project evidence without Llama.'
        return {'answer': fallback, 'sources': [], 'model': 'Evidence-only fallback (no model answer)', 'historical_time': request.time}
    return {'answer': answer, 'sources': sources, 'model': project_assistant.MODEL,
        'historical_time': request.time}

# Engineering extension: all operations are read-only, and hypothetical outputs are separate.
from source import engineering
from fastapi.responses import JSONResponse, HTMLResponse
from html import escape
from functools import lru_cache

@app.get('/api/weather')
def weather_now():
    try: return engineering.current_weather()
    except (OSError, ValueError, KeyError) as error:
        raise HTTPException(503, 'Current weather unavailable; simulated atmosphere retained') from error

@app.get('/api/engineering/fleet')
def engineering_fleet(time:str):
    return engineering.fleet(frame(time)['rows'])

@app.get('/api/engineering/wake')
def engineering_wake(time:str, speed:float|None=None, bearing:float|None=None, ct:float=.8, k:float=.075):
    data=frame(time)['rows']; positions=read_json('geometry.json')['turbines']
    values=[r for r in data if engineering.number(r.get('wind_speed')) and engineering.number(r.get('wind_direction')) and r['wind_speed']>=0]
    if speed is None or bearing is None:
        if not values: raise HTTPException(422,'No historical wind reference; enter both scenario values')
        speed=sum(r['wind_speed'] for r in values)/len(values) if speed is None else speed
        if bearing is None:
            x=sum(np.sin(np.deg2rad(r['wind_direction'])) for r in values); y=sum(np.cos(np.deg2rad(r['wind_direction'])) for r in values)
            if np.hypot(x,y)<1e-8: raise HTTPException(422,'Wind direction ambiguous')
            bearing=float(np.rad2deg(np.arctan2(x,y))%360)
    active={r['turbine'] for r in data if engineering.number(r.get('rotor_speed')) and r['rotor_speed']>0 and engineering.number(r.get('power')) and r['power']>0}
    try: return engineering.jensen(positions,speed,bearing,ct,k,active)
    except ValueError as error: raise HTTPException(422,str(error)) from error

@app.get('/api/engineering/scenario')
def engineering_scenario(speed:float,pitch:float,yaw:float):
    try: return engineering.scenario(speed,pitch,yaw)
    except ValueError as error: raise HTTPException(422,str(error)) from error

@app.get('/api/engineering/report')
def engineering_report(time:str,turbine:int=1,format:str="json"):
    if not 1<=turbine<=6: raise HTTPException(422,'Invalid turbine')
    data=frame(time); selected=[r for r in data['rows'] if r['turbine']==turbine]
    if not selected: raise HTTPException(404,'No measurement at selected interval')
    payload={'title':'Kelmarsh historical condition investigation','creator':project_assistant.PROJECT_CREATOR,'time':data['time'],'turbine':turbine,'measurement':selected[0],'fleet':engineering.fleet(data['rows']),'nearby_events':events(time,days=1,turbine=turbine),'sources':['release/months','release/events.csv.gz','release/manifest.json'],'notice':'Screening evidence, not confirmed diagnosis or maintenance instructions.'}
    if format == 'html':
        def table(rows):
            return '<table>' + ''.join('<tr><th>'+escape(str(k))+'</th><td>'+escape(str(v) if v is not None else 'Unavailable')+'</td></tr>' for k,v in rows) + '</table>'
        readings=selected[0]; names=['power','rotor_speed','wind_speed','wind_direction','ambient_temperature','pitch_a','gearbox_oil_temperature','gearbox_bearing_temperature','generator_bearing_temperature','generator_stator_temperature','score','health','state']
        measured=[(key.replace('_',' '),readings.get(key)) for key in names]
        comparisons=[(key.replace('_',' '),v) for key,v in readings.items() if key.startswith(('expected_','residual_','contribution_'))]
        event_rows=[(str(e.get('start')),f"{e.get('category')} — {e.get('description')}") for e in payload['nearby_events']]
        fleet_rows=[(f"WT-{r['turbine']}",f"{r['power_kw']} kW | {r['health']} | score {r['score']}") for r in payload['fleet']['turbines']]
        html='<!doctype html><html lang="en"><meta charset="utf-8"><title>Kelmarsh condition report</title><style>body{font:15px system-ui;color:#183248;background:#edf3fa;margin:40px auto;max-width:900px;padding:24px}h1{font-size:32px}h2{margin-top:28px}table{width:100%;border-collapse:collapse;background:white}th,td{text-align:left;padding:9px;border-bottom:1px solid #dbe5ee}th{width:45%}small{color:#48647d}@media print{body{background:white;margin:0}}</style><h1>Kelmarsh | Condition investigation</h1><p>Historical UTC: '+escape(data['time'])+' · Turbine '+str(turbine)+'</p><p>Project creator: Richard Wanjala Okello</p><p>'+escape(payload['notice'])+'</p><h2>Recorded measurements</h2>'+table(measured)+'<h2>Predictions and deviations</h2>'+table(comparisons)+'<h2>Fleet context</h2>'+table(fleet_rows)+'<h2>Nearby recorded events (±1 day)</h2>'+ (table(event_rows) if event_rows else '<p>No recorded events returned.</p>')+'<h2>Sources and limitations</h2><p>'+escape('; '.join(payload['sources']))+'</p><p>'+escape(payload['fleet']['note'])+'</p><small>Dataset: Cubico Sustainable Investments, Zenodo 16807551, CC BY 4.0. This is historical screening evidence, not a live connection.</small></html>'
        return HTMLResponse(html,headers={'Content-Disposition':f'attachment; filename="kelmarsh_turbine_{turbine}_condition.html"'})
    if format != 'json': raise HTTPException(422,'Use json or html')
    return JSONResponse(payload,headers={'Content-Disposition':f'attachment; filename="kelmarsh_turbine_{turbine}_condition.json"'})

from threading import BoundedSemaphore
_GEARBOX_SCAN = BoundedSemaphore(1)

@lru_cache(maxsize=12)
def largest_gearbox(turbine, release_path):
    best=None
    for path in sorted((Path(release_path)/'months').glob('202[34]-*.csv.gz')):
        df=pd.read_csv(path,usecols=lambda c:c in {'timestamp','turbine','standardized_gearbox_oil_temperature','eligible'})
        if 'standardized_gearbox_oil_temperature' not in df: continue
        df=df[df.turbine.eq(turbine)&df.eligible.eq(True)].dropna(subset=['standardized_gearbox_oil_temperature'])
        if df.empty: continue
        r=df.loc[df.standardized_gearbox_oil_temperature.abs().idxmax()]
        value=float(r.standardized_gearbox_oil_temperature)
        if best is None or abs(value)>abs(best['standardized_residual']): best={'type':'time','turbine':turbine,'time':pd.Timestamp(r.timestamp).isoformat(),'standardized_residual':value}
    return best

@app.post('/api/engineering/command')
def engineering_command(request:AssistantRequest):
    action=engineering.command(request.question)
    if action and action['type']=='gearbox':
        require()
        if not _GEARBOX_SCAN.acquire(blocking=False):
            raise HTTPException(429,'Another full-history gearbox scan is running.')
        try: action=largest_gearbox(action['turbine'],str(RELEASE))
        finally: _GEARBOX_SCAN.release()
        if not action: raise HTTPException(404,'No eligible held-out gearbox residual found')
    return {'action':action}

@app.get('/api/engineering/research')
def engineering_research():
    import hashlib
    root=ROOT/'reports/engineering_research'
    marker=root/'research_manifest.json'
    if not ready() or not marker.is_file() or json.loads(marker.read_text()).get('release_manifest_sha256')!=hashlib.sha256((RELEASE/'manifest.json').read_bytes()).hexdigest():
        return {'available':False,'results':{},'note':'No completed research matching the active release manifest.'}
    result={}
    for name in ('gearbox_intervals','gearbox_challenger'):
        path=root/(name+'.json')
        if path.is_file(): result[name]=json.loads(path.read_text(encoding='utf-8'))
    path=root/'threshold_sensitivity.csv'
    if path.is_file(): result['threshold_sensitivity']=records(pd.read_csv(path))
    return {'available':bool(result),'results':result,'note':'Exploratory only: previously inspected held-out outcomes; no model or alarm promoted.'}
