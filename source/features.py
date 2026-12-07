"""Convert explicitly reviewed source signals to named engineering quantities."""
import numpy as np
import pandas as pd

INPUTS = ['wind_speed','wind_direction','ambient_temperature','pitch_a']
TARGETS = ['power','rotor_speed','gearbox_oil_temperature','gearbox_bearing_temperature','generator_bearing_temperature','generator_stator_temperature']
BOUNDS = {'wind_speed':(0,40),'wind_direction':(0,360),'ambient_temperature':(-40,60),
          'pitch_a':(-180,180),'pitch_b':(-180,180),'pitch_c':(-180,180),'nacelle_direction':(0,360),
          'power':(-100,2300),'rotor_speed':(0,20)}
BOUNDS.update({s:(-40,180) for s in TARGETS if 'temperature' in s})

def feature_matrix(frame, use_pitch=True):
    """Circular direction encoding; no future values or target measurements."""
    angle=np.deg2rad(frame.wind_direction)
    data={'wind_speed':frame.wind_speed,'direction_sine':np.sin(angle),'direction_cosine':np.cos(angle),
          'ambient_temperature':frame.ambient_temperature}
    if use_pitch: data['pitch_a']=frame.pitch_a
    return pd.DataFrame(data,index=frame.index)

def physical_screen(frame):
    """Never replace defective readings with invented measurements."""
    output=frame.copy()
    for column,(low,high) in BOUNDS.items():
        if column in output:
            v=pd.to_numeric(output[column],errors='coerce'); output[column]=v.where(v.between(low,high))
    return output

def normalize(raw, sources):
    """Each mapping specifies an exact source header and explicit unit conversion."""
    output=pd.DataFrame(index=raw.index)
    for name, spec in sources.items():
        header=spec['header']
        if header not in raw: output[name]=np.nan; continue
        output[name]=pd.to_numeric(raw[header],errors='coerce')*float(spec.get('scale',1))+float(spec.get('offset',0))
    return physical_screen(output)
