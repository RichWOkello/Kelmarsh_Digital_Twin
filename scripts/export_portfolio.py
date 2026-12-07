"""Export a reviewed, compact seven-day example from the existing release; no retraining."""
import argparse
import json
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
# Explicit allowlist; never copy arbitrary columns, source files or private review notes.
SIGNALS=('power','rotor_speed','wind_speed','wind_direction','ambient_temperature','gearbox_oil_temperature','gearbox_bearing_temperature','generator_bearing_temperature','generator_stator_temperature','pitch_a','pitch_b','pitch_c','nacelle_direction')
FIELDS=set(('turbine','timestamp','health','state','score','eligible','alarm','instant_score')) | set(SIGNALS) | {prefix+k for prefix in ('expected_','residual_','standardized_','contribution_','peer_difference_') for k in SIGNALS}

def rows(frame):
    return json.loads(frame.to_json(orient='records',date_format='iso',double_precision=6))

def export(release, output, start='2023-06-01', days=7):
    from source.terrain_overlay import load_geometry
    from source import fast_answers
    manifest=json.loads((release/'manifest.json').read_text(encoding='utf-8-sig'))
    if manifest.get('measurement_source')!='original': raise ValueError('Expected original-measurement release; review source before publishing.')
    t0=pd.Timestamp(start,tz='UTC'); t1=t0+pd.Timedelta(days=days)
    if not 1<=days<=14 or t0 < pd.Timestamp('2023-01-01',tz='UTC') or t1>pd.Timestamp('2025-01-01',tz='UTC'):
        raise ValueError('Choose 1–14 days entirely inside held-out 2023–2024.')
    parts=[]
    for month in pd.period_range(t0.tz_localize(None),(t1-pd.Timedelta(seconds=1)).tz_localize(None),freq='M'):
        data=pd.read_csv(release/'months'/f'{month}.csv.gz',usecols=lambda c:c in FIELDS,low_memory=False)
        data.timestamp=pd.to_datetime(data.timestamp,utc=True,format='mixed')
        parts.append(data[(data.timestamp>=t0)&(data.timestamp<t1)])
    data=pd.concat(parts,ignore_index=True).sort_values(['timestamp','turbine'])
    if data.empty or data.duplicated(['timestamp','turbine']).any() or set(data.turbine)!=set(range(1,7)):
        raise ValueError('Empty, duplicate or incomplete fleet export.')
    if not {'timestamp','turbine','power','wind_speed','rotor_speed'}.issubset(data.columns): raise ValueError('Missing required measurements.')
    data.timestamp=data.timestamp.dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    geom=load_geometry(release)
    # Publish only known geometry and terrain fields, not private review notes.
    geometry={k:geom[k] for k in ('turbines','origin','coordinate_reference','elevation_datum','source','terrain') if k in geom}
    if geometry.get('terrain'):
        terrain=geometry['terrain']; geometry['terrain']={k:terrain[k] for k in ('x','z','heights','source') if k in terrain}
    metrics=pd.read_csv(release/'model_metrics.csv'); ev=pd.read_csv(release/'evaluation.csv')
    power=metrics[(metrics.target=='power')&(metrics.partition=='test')]
    if len(power)!=6: raise ValueError('Expected six held-out power results.')
    summary={'power_r2':float(power.coefficient_of_determination.mean()),'power_mae':float(power.mean_absolute_error.mean()),'eligible_events':int(ev.eligible_failures.sum()),'detected_events':int(ev.detected_failures.sum()),'false_alarms':int(ev.false_alarm_episodes.sum()),'unassessable_events':int(ev.unassessable_failures.sum())}
    failures=pd.read_csv(release/'failures.csv'); lead=pd.to_numeric(failures.loc[failures.detected.astype(str).str.lower().eq('true'),'lead_days'],errors='coerce').dropna(); summary['mean_lead_days']=float(lead.mean()) if len(lead) else None
    # Only event rows intersecting the replay sample. Full held-out evaluation stays separate.
    event_path=release/'events.csv.gz'
    events=[]
    if event_path.is_file():
        e=pd.read_csv(event_path,usecols=lambda c:c in ('turbine','start','end','category','description'),low_memory=False)
        for col in ('start','end'): e[col]=pd.to_datetime(e[col],utc=True,format='mixed',errors='coerce')
        e=e[e.start.notna() & e.end.notna() & (e.end>=e.start) & (e.end>=t0) & (e.start<t1) & e.turbine.isin(range(1,7))].copy()
        for col in ('start','end'): e[col]=e[col].dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        events=rows(e)
    # Publish only calibration numbers used by the inspector, never the review configuration.
    th_path=release/'thresholds.json'; thresholds={}
    if th_path.is_file():
        th=json.loads(th_path.read_text(encoding='utf-8-sig'))
        thresholds={str(k):{n:v[n] for n in ('amber','red','persistence') if n in v and isinstance(v[n],(int,float))} for k,v in th.items() if isinstance(v,dict) and str(k) in {'1','2','3','4','5','6'}}
    safe_metrics=[c for c in ('turbine','target','model','pitch','partition','rows','mean_absolute_error','root_mean_squared_error','coefficient_of_determination','selected') if c in metrics]
    safe_failures=[c for c in ('turbine','failure_start','description','eligible','monitored_intervals','alarm_time','lead_days','detected','window_days') if c in failures]
    audit=fast_answers.answer('data audit',release,[],1,None)
    payload={'schema':2,'dataset':manifest['dataset'],'start':t0.isoformat(),'end_exclusive':t1.isoformat(),'days':days,'summary':summary,
             'model_metrics':rows(metrics.loc[metrics.partition=='test',safe_metrics]),'evaluation':rows(ev),'rows':rows(data),
             'events':events,'events_available':event_path.is_file(),'failures':rows(failures[safe_failures]),'thresholds':thresholds,
             'evidence':{'metrics':fast_answers.metrics(release),'warnings':fast_answers.warnings(release),'method':fast_answers.METHOD,'audit':audit[0] if audit else None}}
    output.mkdir(parents=True,exist_ok=True)
    for name,obj in [('portfolio.json',payload),('geometry.json',geometry)]:
        raw=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8');
        if len(raw)>25_000_000: raise ValueError(f'{name} exceeds portfolio size cap')
        (output/name).write_bytes(raw)
    print(f'Exported {len(data):,} actual turbine records; {data.timestamp.nunique():,} timestamps. {output}')
    print('Review docs/data for redistribution and privacy before staging. Original release unchanged. Aerial photo not exported; measured terrain included if validated.')
    print(f'Published event records overlapping sample: {len(events)}; full held-out warning cases: {len(failures)}.')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--publish-reviewed',action='store_true',help='Confirm review of public measurements and terrain licence/attribution');p.add_argument('--start',default='2023-06-01');p.add_argument('--days',type=int,default=7);a=p.parse_args()
    if not a.publish_reviewed: p.error('Review the dataset and terrain redistribution terms, then pass --publish-reviewed.')
    export(ROOT/'public/release',ROOT/'docs/data',a.start,a.days)
if __name__=='__main__':main()
