"""Compare the existing original release with an isolated reference-data rebuild."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd
from scripts.build_project import build
from scripts.compare_evaluations import compare_tables
from source.acquisition import ROOT


def run(original, output, review):
    original=original.resolve(); output=output.resolve()
    if original==output or original in output.parents: raise ValueError('Research output must be outside active release')
    manifest=json.loads((original/'manifest.json').read_text())
    if manifest.get('measurement_source')!='original': raise ValueError('Original measurement release required')
    if hashlib.sha256(review.read_bytes()).hexdigest()!=manifest.get('source_review_sha256'):
        raise ValueError('Review differs from the original trained release. Do not compare different policies.')
    output.mkdir(parents=True,exist_ok=True); reference=output/'reference'
    if not (reference/'manifest.json').exists():
        build(ROOT/'data/raw', ROOT/'data/audited/full', review, reference, measurement_source='reference', enable_sequence=bool(manifest.get('sequence_enabled')))
    other=json.loads((reference/'manifest.json').read_text())
    for key in ('source_review_sha256','sequence_enabled','test_start'):
        if manifest.get(key)!=other.get(key): raise ValueError('Release policy mismatch: '+key)
    if other.get('measurement_source')!='reference': raise ValueError('Expected reference-data release')
    for name,keys in [('evaluation.csv',['turbine']),('failures.csv',['turbine','failure_start']),('model_metrics.csv',['turbine','target','partition','model','pitch'])]:
        compared=compare_tables(pd.read_csv(original/name),pd.read_csv(reference/name),keys)
        compared.to_csv(output/('comparison_'+name),index=False)
    print('Comparison complete. Active release was not modified.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--original',type=Path,default=ROOT/'public/release');p.add_argument('--output',type=Path,default=ROOT/'reports/sensitivity/compare_existing');p.add_argument('--review',type=Path,default=ROOT/'config/review.json');a=p.parse_args();run(a.original,a.output,a.review)
