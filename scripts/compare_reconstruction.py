"""Compare an audited first-occurrence table with a downloaded reference file.

The reference file must be the unchanged original from the researchers' Zenodo
record 23171808. This tool checks its published checksum and compares all values.
"""
import argparse
from pathlib import Path
import json
import pandas as pd
from source.acquisition import digest
from source.data_audit import reconstruct

REFERENCE_CHECKSUMS = {
    (1,2023):'79315a7e7dcb8f1e3661393b15faf417', (1,2024):'73d3719ee315e936e68920e04d1633bc',
    (2,2023):'1f9ed863b96748eeab2aa6d9b8f0a16f', (2,2024):'d88be5dbbb318b3ea0140519fdf44e77',
    (3,2023):'fdefaf0ae97284a72b427e2a2b7a40a5', (3,2024):'cc9064524413e26b4614ae895b4ebfc4',
    (4,2023):'9ef706b65bbdc8c349f4536510cee033', (4,2024):'ca423ae4eefcc89afaedb13fcdded436',
    (5,2023):'affa6f4b0f1f441ff687b366f1e70cc0', (5,2024):'c2537346df1178c42cb118c074f166a0',
    (6,2023):'2672c4b79c3489e0860a89b2faad09a2', (6,2024):'281237129a7e9ea2daa528a256cbff16',
}
# Pin the reference checksums as published by Zenodo, not locally calculated values.


def compare_tables(a, b):
    if not a.index.equals(b.index) or list(a.columns)!=list(b.columns):
        return {'identical':False,'reason':'timestamp index or source column mismatch'}
    counts={}
    for column in a:
        x,y=a[column],b[column]
        unequal=~(x.eq(y)|(x.isna()&y.isna()))
        if unequal.any(): counts[column]=int(unequal.sum())
    return {'identical':not counts,'differing_cells_by_column':counts,'compared_rows':len(a),'compared_columns':len(a.columns)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--year',type=int,choices=[2023,2024],required=True)
    parser.add_argument('--turbine',type=int,choices=range(1,7),required=True)
    parser.add_argument('--audited',type=Path,required=True,help='Canonical first occurrence compressed table')
    parser.add_argument('--reference',type=Path,required=True,help='Reference reconstructed original file')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    expected=REFERENCE_CHECKSUMS[(args.turbine,args.year)]
    if expected is None:
        raise ValueError('Reference checksum not available in local manifest; verify against Zenodo before use.')
    if digest(args.reference)!=expected:
        raise ValueError('Reference checksum mismatch. Obtain the original reconstructed file.')
    a=pd.read_csv(args.audited,dtype=str,index_col='timestamp',keep_default_na=False,na_values=['','NaN','nan'])
    a.index=pd.to_datetime(a.index,utc=True,format='mixed')
    b,_,summary,*_=reconstruct(lambda:args.reference.open('rb'),args.year)
    result=compare_tables(a,b)
    result.update(reference_checksum_verified=True,reference_raw_rows=summary['raw_rows'],year=args.year,turbine=args.turbine)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
    if not result['identical']: raise SystemExit(2)

if __name__=='__main__': main()
