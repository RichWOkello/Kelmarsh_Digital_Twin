"""One entry point for all stages. A real source review is the only manual gate."""
import argparse,subprocess,sys,json
from pathlib import Path
from source.acquisition import ROOT

def run(*args): subprocess.run([sys.executable,'-m',*args],cwd=ROOT,check=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--skip-download',action='store_true');p.add_argument('--skip-audit',action='store_true');p.add_argument('--skip-references',action='store_true');p.add_argument('--terrain');p.add_argument('--terrain-source');p.add_argument('--terrain-datum');p.add_argument('--enable-sequence',action='store_true');a=p.parse_args()
    if not a.skip_download: run('scripts.download_data','--all')
    run('scripts.inspect_sources')
    if not a.skip_audit: run('scripts.run_audit','--years',*map(str,range(2016,2025)),'--output','data/audited/full')
    run('scripts.suggest_review')
    if not a.skip_references: run('scripts.verify_references','--keep')
    review=ROOT/'config/review.json'
    if not review.exists() or not json.loads(review.read_text(encoding='utf-8-sig')).get('approved'):
        print('\nSource review required. Read reports/REVIEW_GUIDE.md. After approving config/review.json, rerun with --skip-download --skip-audit --skip-references. No model training or real-data release has occurred.');sys.exit(2)
    args=['scripts.build_project'];
    if a.enable_sequence: args+=['--enable-sequence']
    if a.terrain: args+=['--terrain',a.terrain,'--terrain-source',a.terrain_source or '', '--terrain-datum',a.terrain_datum or '']
    run(*args);run('scripts.plot_results')
