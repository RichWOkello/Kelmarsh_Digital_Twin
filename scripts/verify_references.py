"""Retrieve and compare the twelve published reconstructed tables, one at a time."""
import argparse,json,shutil
from pathlib import Path
from urllib.request import Request,urlopen
import pandas as pd
from source.acquisition import ROOT,digest
from source.data_audit import reconstruct
from scripts.compare_reconstruction import REFERENCE_CHECKSUMS,compare_tables

def verify_all(audit,cache,output,keep=False):
    cache.mkdir(parents=True,exist_ok=True); output.mkdir(parents=True,exist_ok=True)
    for (t,y),checksum in REFERENCE_CHECKSUMS.items():
        name=f'Turbine_Data_Kelmarsh_{t}_{y}_reconstructed.csv'; path=cache/name; temp=path.with_suffix('.part')
        if not path.exists():
            try:
                with urlopen(Request(f'https://zenodo.org/records/23171808/files/{name}?download=1',headers={'User-Agent':'Kelmarsh research project/1.0'}),timeout=120) as response,temp.open('wb') as file: shutil.copyfileobj(response,file,1024*1024)
                if digest(temp)!=checksum: raise ValueError('Reference checksum mismatch')
                temp.replace(path)
            finally: temp.unlink(missing_ok=True)
        if digest(path)!=checksum: raise ValueError('Reference checksum mismatch: '+name)
        a=pd.read_csv(audit/str(y)/f'turbine_{t}'/'first_occurrence_measurements.csv.gz',dtype=str,index_col='timestamp',keep_default_na=False,na_values=['','NaN','nan']); a.index=pd.to_datetime(a.index,utc=True,format='mixed')
        b,_,_,*_=reconstruct(lambda:path.open('rb'),y)
        result=compare_tables(a,b); result.update(reference_checksum_verified=True,turbine=t,year=y,reference_checksum=checksum)
        (output/f'{y}_turbine_{t}.json').write_text(json.dumps(result,indent=2)); print(y,t,result['identical'],flush=True)
        if not result['identical']: raise ValueError('Reconstruction mismatch; investigate before training')
        if not keep: path.unlink()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--audit',type=Path,default=ROOT/'data/audited/full'); p.add_argument('--cache',type=Path,default=ROOT/'data/raw/references'); p.add_argument('--output',type=Path,default=ROOT/'reports/reference_checks'); p.add_argument('--keep',action='store_true'); a=p.parse_args(); verify_all(a.audit,a.cache,a.output,a.keep)
