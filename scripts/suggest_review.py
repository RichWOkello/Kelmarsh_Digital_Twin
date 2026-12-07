"""Prepare exact-header candidates for review. Never marks a source approved."""
import argparse,json,re
from pathlib import Path
import pandas as pd
from source.acquisition import ROOT
from source.data_audit import base_unit
CANDIDATES={
'wind_speed': ['wind speed sensor 2','wind speed sensor 1'],
'wind_direction':['wind direction'], 'ambient_temperature':['ambient temperature','outside temperature','outdoor temperature'],
'pitch_a':['blade angle (pitch position) a','pitch angle a','pitch angle'], 'pitch_b':['blade angle (pitch position) b','pitch angle b'], 'pitch_c':['blade angle (pitch position) c','pitch angle c'],
'nacelle_direction':['nacelle direction','yaw bearing angle','nacelle position'], 'power':['power','active power'],'rotor_speed':['rotor speed'],
'gearbox_oil_temperature':['gear oil temperature','gearbox oil temperature'], 'gearbox_bearing_temperature':['front bearing temperature','gearbox bearing temperature'],
'generator_bearing_temperature':['generator bearing front temperature','generator bearing rear temperature'], 'generator_stator_temperature':['stator temperature 1','generator stator temperature']}
def suggest(audit,output):
    mappings=pd.read_csv(audit/'mapping_review.csv',dtype=str).fillna(''); matches={}
    for name,aliases in CANDIDATES.items():
        options=mappings[mappings.signal.map(lambda x:base_unit(x)[0].casefold() in aliases)&mappings.mapping_candidate_rows.ne('')]
        matches[name]=options[['signal','header_unit','mapping_candidate_rows']].drop_duplicates().to_dict('records')
    output.write_text(json.dumps(matches,indent=2)); print('Review candidates written; no signal approved.')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--audit',type=Path,default=ROOT/'data/audited/full'); p.add_argument('--output',type=Path,default=ROOT/'reports/signal_candidates.json'); a=p.parse_args(); suggest(a.audit,a.output)
