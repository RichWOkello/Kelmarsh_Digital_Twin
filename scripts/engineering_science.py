"""Read-only sensitivity, interval calibration and gearbox challenger on local release.
No trained release files are modified. Results are exploratory after prior test review.
"""
import argparse
import json
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from source.model_training import alarms, metrics, TRAIN_END, VALIDATION_END, SCALE_END, TEST_START
from source.evaluation import evaluate
from source.events import training_guard
from source.features import feature_matrix

TARGET='gearbox_oil_temperature'

def frames(release,turbine):
    columns={'timestamp','turbine','eligible','score','power','rotor_speed','wind_speed','wind_direction','ambient_temperature','pitch_a',TARGET,'expected_'+TARGET,'residual_'+TARGET}
    parts=[]
    for p in sorted((release/'months').glob('*.csv.gz')):
        df=pd.read_csv(p,usecols=lambda c:c in columns)
        parts.append(df.loc[df.turbine.eq(turbine)])
    if not parts: raise ValueError('Release contains no monthly frames')
    f=pd.concat(parts,ignore_index=True);f.timestamp=pd.to_datetime(f.timestamp,utc=True,format='mixed');f=f.set_index('timestamp').sort_index()
    if f.index.has_duplicates: raise ValueError('Duplicate timestamps')
    return f

def safe_guard(f,events,lower,upper):
    part=f.loc[(f.index>=lower)&(f.index<upper-pd.Timedelta(days=14))]
    return training_guard(part,events[events.start<upper]).reindex(f.index,fill_value=False)

def interval_stats(f,events,turbine):
    if TARGET not in f or 'expected_'+TARGET not in f: return {'turbine':turbine,'status':'target unavailable'}
    # Calibrate using the existing independent scale window only, with the original training exclusion.
    cal=safe_guard(f,events,VALIDATION_END,SCALE_END)
    actual=f[TARGET]; pred=f['expected_'+TARGET]; errors=(actual-pred).abs().loc[cal].dropna().sort_values()
    if len(errors)<100:return {'turbine':turbine,'status':'insufficient calibration'}
    q=min(len(errors)-1,int(np.ceil((len(errors)+1)*.90))-1); half=float(errors.iloc[q]); test=(f.index>=TEST_START)&f.eligible&actual.notna()&pred.notna()
    covered=(actual-pred).abs().loc[test].le(half)
    return {'turbine':turbine,'status':'exploratory marginal interval','nominal_coverage':.9,'half_width_celsius':half,'calibration_rows':len(errors),'test_rows':len(covered),'observed_coverage':float(covered.mean()) if len(covered) else None,'note':'Temporal dependence and distribution shift invalidate an exchangeability guarantee.'}

def challenger(f,events,turbine):
    if TARGET not in f:return {'turbine':turbine,'status':'target unavailable'}
    # Exogenous thermal history only: no target temperatures, future rows or random split.
    regular=f.reindex(pd.date_range(f.index.min(),f.index.max(),freq='10min',tz='UTC'))
    x=feature_matrix(regular)
    for col in ('wind_speed','ambient_temperature','pitch_a'):
        for steps in (6,36,144):x[f'{col}_mean_past_{steps}']=regular[col].shift(1).rolling(steps,min_periods=steps).mean()
    x=x.reindex(f.index);y=f[TARGET];complete=x.notna().all(axis=1)&y.notna();train=safe_guard(f,events,f.index.min(),TRAIN_END)&complete
    validation=safe_guard(f,events,TRAIN_END,VALIDATION_END)&complete
    test=(f.index>=TEST_START)&f.eligible&complete&f['expected_'+TARGET].notna()
    if min(int(train.sum()),int(validation.sum()),int(test.sum()))<500:return {'turbine':turbine,'status':'insufficient shared coverage'}
    fitted=HistGradientBoostingRegressor(max_iter=180,max_leaf_nodes=31,l2_regularization=1,random_state=42)
    subset=x.loc[train].sample(min(int(train.sum()),60000),random_state=42);fitted.fit(subset,y.loc[subset.index])
    valid_pred=fitted.predict(x.loc[validation]); test_pred=fitted.predict(x.loc[test]); baseline=f.loc[test,'expected_'+TARGET]
    return {'turbine':turbine,'status':'exploratory challenger, no release promotion','training_rows':len(subset),'validation':metrics(y.loc[validation],valid_pred),'shared_test_challenger':metrics(y.loc[test],test_pred),'shared_test_original':metrics(y.loc[test],baseline),'note':'Prior test outcomes already known; independent future evaluation required.'}

def run(release,out,fit_challenger=False):
    if not (release/'manifest.json').is_file():raise ValueError('Reviewed release required')
    if out.resolve()==release.resolve() or release.resolve() in out.resolve().parents:raise ValueError('Keep research output outside release')
    out.mkdir(parents=True,exist_ok=True)
    (out/'research_manifest.json').unlink(missing_ok=True)
    if not fit_challenger:(out/'gearbox_challenger.json').unlink(missing_ok=True)
    events=pd.read_csv(release/'events.csv.gz');events.start=pd.to_datetime(events.start,utc=True,format='mixed');events.end=pd.to_datetime(events.end,utc=True,format='mixed')
    thresholds=json.loads((release/'thresholds.json').read_text());sensitivity=[];intervals=[];challengers=[]
    for turbine in range(1,7):
        print('Research turbine',turbine,flush=True);f=frames(release,turbine);e=events[events.turbine.eq(turbine)];th=thresholds[str(turbine)]
        # Predeclared sensitivity grid, not a test-set optimization.
        for scale in (.85,1,1.15,1.3):
            for persistence in (3,6,12):
                candidate=dict(th,red=th['red']*scale,amber=min(th['amber'],th['red']*scale),persistence=persistence)
                assessed=alarms(f,candidate);summary,_,_=evaluate(assessed,e,turbine,[])
                sensitivity.append(dict(summary,red_multiplier=scale,persistence=persistence))
        intervals.append(interval_stats(f,e,turbine))
        if fit_challenger:challengers.append(challenger(f,e,turbine))
    pd.DataFrame(sensitivity).to_csv(out/'threshold_sensitivity.csv',index=False)
    (out/'gearbox_intervals.json').write_text(json.dumps(intervals,indent=2,allow_nan=False))
    if fit_challenger:(out/'gearbox_challenger.json').write_text(json.dumps(challengers,indent=2,allow_nan=False))
    (out/'research_manifest.json').write_text(json.dumps({'release_manifest_sha256':hashlib.sha256((release/'manifest.json').read_bytes()).hexdigest(),'gearbox_challenger':fit_challenger},indent=2))
    (out/'README.txt').write_text('Exploratory sensitivity on already reviewed test outcomes. Do not select or publish a replacement alarm from this grid. Independent prospective evidence is still required. No source release modification.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,default=Path('public/release'));p.add_argument('--output',type=Path,default=Path('reports/engineering_research'));p.add_argument('--gearbox-challenger',action='store_true');a=p.parse_args();run(a.release,a.output,a.gearbox_challenger)
