"""Read-only engineering estimates. No outputs are operational control commands."""
import math
import re
from datetime import datetime, timezone
from functools import lru_cache
from urllib.parse import urlencode
from urllib.request import urlopen
import json
import time

D = 92.0
RATED = 2050.0

def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def signed_angle(a, b):
    return (a-b+180)%360-180

def circle_overlap(r, s, d):
    if d >= r+s: return 0.0
    if d <= abs(r-s): return min(r,s)**2/s**2
    a=math.acos(max(-1,min(1,(d*d+r*r-s*s)/(2*d*r))))
    b=math.acos(max(-1,min(1,(d*d+s*s-r*r)/(2*d*s))))
    area=r*r*a+s*s*b-.5*math.sqrt(max(0,(-d+r+s)*(d+r-s)*(d-r+s)*(d+r+s)))
    return area/(math.pi*s*s)

def jensen(positions, speed, bearing, ct=.8, k=.075, active=None):
    """Rotor overlap weighted top-hat deficits; root-sum-square superposition."""
    if not all(number(v) for v in (speed,bearing,ct,k)) or not (0<=speed<=60 and 0<=ct<1 and .01<=k<=.2):
        raise ValueError('Invalid wake parameters')
    pairs=[]; out=[]
    for p in positions:
        deficits=[]
        for q in positions:
            if p['turbine']==q['turbine'] or (active is not None and q['turbine'] not in active): continue
            theta=math.radians(bearing+q.get('true_north_bearing',0)); ux,uz=-math.sin(theta),math.cos(theta)
            dx,dz=p['x']-q['x'],p['z']-q['z']; along=dx*ux+dz*uz
            if along<=0: continue
            cross=math.hypot(dx*uz-dz*ux,(p['elevation']+p['hub_height'])-(q['elevation']+q['hub_height']))
            radius=D/2+k*along; overlap=circle_overlap(radius,D/2,cross)
            deficit=(1-math.sqrt(1-ct))/(1+2*k*along/D)**2
            if overlap>0:
                deficits.append(overlap*deficit); pairs.append(dict(upstream=q['turbine'],downstream=p['turbine'],distance_m=along,overlap=overlap,deficit_fraction=overlap*deficit))
        loss=min(.95,math.sqrt(sum(v*v for v in deficits)))
        out.append(dict(turbine=p['turbine'],speed_ms=speed*(1-loss),deficit_fraction=loss))
    return {'turbines':out,'pairs':pairs,'speed_ms':speed,'bearing_from_deg':bearing,'ct':ct,'k':k,'note':'Uncalibrated Jensen/Park screening estimate; uniform inflow, assumed thrust and expansion; bearing convention provisional. Not measured airflow or CFD.'}

def fleet(rows):
    by={r['turbine']:r for r in rows}; items=[]
    for i in range(1,7):
        r=by.get(i,{}); p=r.get('power'); expected=r.get('expected_power'); score=r.get('score')
        yaw=(signed_angle(r['nacelle_direction'],r['wind_direction']) if number(r.get('nacelle_direction')) and number(r.get('wind_direction')) else None)
        loss=max(0,expected-p)/6 if r.get('eligible') is True and number(p) and number(expected) else None
        components={k:abs(v) for k,v in r.items() if k.startswith('standardized_') and number(v)}
        items.append(dict(turbine=i,power_kw=p if number(p) else None,expected_kw=expected if number(expected) else None,health=r.get('health','grey'),state=r.get('state','unknown'),score=score if number(score) else None,wind_ms=r.get('wind_speed'),yaw_proxy_deg=yaw,shortfall_kwh=loss,relative_power=p/expected if number(p) and number(expected) and expected>100 and r.get('eligible') is True else None,component_deviation=components))
    observed=[r['power_kw'] for r in items if r['power_kw'] is not None]
    return {'turbines':items,'observed_kw':sum(observed) if observed else None,'coverage':len(observed),'capacity_kw':6*RATED,'note':'Historical 10-minute means. Positive shortfall is a model-relative screening estimate only for eligible intervals; not proven lost energy. Yaw proxy assumes same orientation convention; component deviation is not remaining life.'}

def scenario(speed,pitch,yaw):
    if not all(number(v) for v in (speed,pitch,yaw)) or not(0<=speed<=35 and 0<=pitch<=90 and -90<=yaw<=90): raise ValueError('Scenario out of range')
    # Generic cubic curve, assumed cut-in, rated and cut-out; no OEM calibration.
    base=0 if speed<3 or speed>=25 else RATED*min(1,max(0,(speed**3-3**3)/(12**3-3**3)))
    factor=max(0,math.cos(math.radians(pitch)))**3*max(0,math.cos(math.radians(yaw)))**3
    return {'power_kw':base*factor,'baseline_kw':base,'difference_kw':base*(1-factor),'note':'Hypothetical generic cubic power curve; assumed 3/12/25 m/s cut-in/rated/cut-out and cosine-cubed pitch/yaw heuristic. Not an OEM controller, validated pitch model, or real control command.'}

@lru_cache(maxsize=2)
def weather(bucket):
    params={'latitude':52.4014,'longitude':-.9431,'current':'temperature_2m,cloud_cover,precipitation,weather_code,visibility,wind_speed_10m,wind_direction_10m','wind_speed_unit':'ms','timezone':'UTC','forecast_days':1}
    with urlopen('https://api.open-meteo.com/v1/forecast?'+urlencode(params),timeout=7) as response:
        payload=json.load(response)
    current=payload['current']; units=payload['current_units']
    if not current.get('time'): raise ValueError('Weather timestamp absent')
    return {'current':current,'units':units,'source':'Open-Meteo current model estimates (not site observations)','retrieved_utc':datetime.now(timezone.utc).isoformat()}

def current_weather(): return weather(int(time.time()//600))

def command(question):
    """Only explicit allowlisted commands; never execute free-form model output."""
    q=question.strip().lower().rstrip('?.!')
    words={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6}
    m=re.fullmatch(r'(?:show|open|inspect|go to|navigate to) turbine (0?[1-6]|one|two|three|four|five|six)',q)
    if m: return {'type':'navigate','turbine':words.get(m[1],int(m[1]) if m[1].isdigit() else 0)}
    m=re.fullmatch(r'(?:jump to|replay|change date to) (20\d\d-\d\d-\d\d)(?:[ t](\d\d:\d\d))?(?: utc)?',q)
    if m:
        try: t=datetime.fromisoformat(m[1]+'T'+(m[2] or '00:00')+':00+00:00')
        except ValueError: return None
        if 2016<=t.year<=2024: return {'type':'time','time':t.isoformat()}
    if q in ('show charts','generate charts','show signal charts'): return {'type':'charts'}
    if q in ('compare turbines','show fleet','open control room'): return {'type':'fleet'}
    if q in ('show events','show failure events','retrieve failure events'): return {'type':'events'}
    if q in ('generate report','download maintenance report','generate maintenance report'): return {'type':'report'}
    m=re.fullmatch(r'(?:show|find) (?:me )?the (?:most significant|largest) gearbox (?:oil )?anomaly for turbine (0?[1-6]|one|two|three|four|five|six)',q)
    if m: return {'type':'gearbox','turbine':words.get(m[1],int(m[1]) if m[1].isdigit() else 0)}
    return None
