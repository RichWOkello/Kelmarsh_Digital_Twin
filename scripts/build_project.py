"""Build the complete reduced historical replay package after source review."""
import argparse,csv,json,re,zipfile,shutil,hashlib
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from source.acquisition import ROOT,manifest,verified,digest
from source.data_audit import mapping_candidates,reconstruct
from source.features import INPUTS,TARGETS,normalize
from source.events import normalize_events,align,training_guard
from source.geometry import layout,terrain_from_raster
from source.model_training import fit_turbine,residuals,residual_scale,scores,calibrate,alarms,fleet_reference,TRAIN_END,VALIDATION_END,SCALE_END,TEST_START
from source.evaluation import evaluate

def verify_reconstruction_evidence(summary, reports, turbine, year):
    """Require matching inventory, no conflicts and a pinned independent comparison."""
    from scripts.compare_reconstruction import REFERENCE_CHECKSUMS

    expected_rows = 52560 if year == 2023 else 52704
    expected_raw = 2174760 if year == 2023 else 2174904
    valid_summary = (
        summary.get('year') == year
        and summary.get('turbine') == turbine
        and summary.get('raw_rows') == expected_raw
        and summary.get('unique_grid_rows') == expected_rows
        and summary.get('blocks') == 81
        and summary.get('missing_grid_rows') == 0
        and summary.get('invalid_timestamp_rows') == 0
        and summary.get('conflicting_rows') == 0
        and summary.get('published_inventory_counts_match') is True
    )
    report = json.loads((reports / f'{year}_turbine_{turbine}.json').read_text())
    valid_reference = (
        report.get('year') == year
        and report.get('turbine') == turbine
        and report.get('identical') is True
        and report.get('reference_checksum_verified') is True
        and report.get('reference_checksum') == REFERENCE_CHECKSUMS[(turbine, year)]
        and report.get('compared_rows') == expected_rows
        and report.get('compared_columns') == 311
        and report.get('differing_cells_by_column') == {}
    )
    if not (valid_summary and valid_reference):
        raise ValueError(f'Reconstruction evidence failed for {year}, turbine {turbine}')


def ambiguity_mask(flags, independently_verified=False):
    """Keep conflicts excluded; identical populated copies are not conflicts."""
    ambiguous = flags.conflicting_copies.gt(0)
    if not independently_verified:
        ambiguous = ambiguous | flags.later_populated_copies.gt(0)
    return ambiguous


def read_review_configuration(path):
    """Read the configuration without relying on the operating system encoding."""
    return json.loads(path.read_text(encoding='utf-8-sig'))


def require_measurement_headers(columns, headers, source):
    """Distinguish a missing measurement column from an empty sensor history."""
    missing = sorted(set(headers).difference(columns))
    if missing:
        raise ValueError(
            f'Missing reviewed measurement headers in {source}: {missing!r}. '
            'Check configuration encoding and exact measurement names. '
            'An empty sensor column is allowed, but an absent header requires review.'
        )


def read_audited_measurements(path, sources):
    """Load exact reviewed columns, preserving missing measurements and timestamps."""
    headers = {spec['header'] for spec in sources.values()}
    raw = pd.read_csv(
        path,
        usecols=lambda column: column == 'timestamp' or column in headers,
        index_col='timestamp',
        low_memory=False,
        encoding='utf-8-sig',
    )
    require_measurement_headers(raw.columns, headers, path)
    raw.index = pd.to_datetime(raw.index, utc=True, format='mixed')
    return raw


def load_review(path, raw, audit, *, coverage_check_only=False):
    review = read_review_configuration(path)
    status = json.loads((audit / 'run_status.json').read_text(encoding='utf-8-sig'))
    if status['status']!='audit_generated_review_required' or status['completed_turbine_years']!=54: raise ValueError('Complete the checksum-verified 54 turbine-year audit first')
    if not all(review.get(k) for k in ['event_coverage_confirmed', 'reference_reconstruction_reviewed']):
        raise ValueError('Event inventory and reconstruction must be reviewed first')
    if not coverage_check_only and not all(review.get(k) for k in ['approved', 'reviewer']):
        raise ValueError('Source review is not approved. Read reports/REVIEW_GUIDE.md.')
    if review.get('timestamp_convention') not in {'start', 'end'} or not review.get('pitch_convention_reviewed'):
        raise ValueError('Review timestamp and pitch conventions before continuing')
    if not review.get('directions_are_true_north_clockwise_from') and not review.get('provisional_direction_assumption'):
        raise ValueError('Document the directional convention or explicit provisional assumption')
    reports = ROOT / review.get('reference_reports_directory', 'reports/reference_checks')
    for turbine in range(1, 7):
        for year in (2023, 2024):
            folder = audit / str(year) / f'turbine_{turbine}'
            summary = json.loads((folder / 'summary.json').read_text())
            verify_reconstruction_evidence(summary, reports, turbine, year)
    sources=review['signal_sources']; required=set(INPUTS+['power','rotor_speed','nacelle_direction'])
    if not required<=sources.keys(): raise ValueError(f'Missing reviewed quantities: {required-sources.keys()}')
    for item in manifest()['files']:
        if item['kind']!='optional_meter' and not verified(raw/item['name'],item): raise ValueError('Missing or invalid raw source: '+item['name'])
    with (raw/'Kelmarsh_WT_dataSignalMapping.csv').open(encoding='utf-8-sig',newline='') as f: mapping=list(csv.reader(f))
    for name,spec in sources.items():
        if name not in set(INPUTS+TARGETS+['pitch_b','pitch_c','nacelle_direction']): raise ValueError('Unsupported quantity '+name)
        if not spec.get('unit') or not spec.get('meaning') or not spec.get('mapping_row'): raise ValueError('Document unit, meaning and mapping row for '+name)
        index=int(spec['mapping_row'])
        if not 1<=index<=len(mapping): raise ValueError('Mapping row out of bounds')
        result=mapping_candidates([spec['header']],mapping)[0]
        if str(index) not in result['mapping_candidate_rows'].split(';'): raise ValueError(f'Mapping evidence does not match {name}; inspect exact mapping tokens')
    if not review.get('static_schema',{}).get('elevation_datum'): raise ValueError('Static vertical datum must be documented, or marked unknown for flat ground only')
    return review

def event_table(raw,review):
    schema=review['event_schema']; pattern=re.compile(schema['member_pattern'],re.I); frames=[]; coverage=set()
    if not schema['member_pattern'] or not schema['code_categories']: raise ValueError('Provide reviewed event filename pattern and categories')
    for item in manifest()['files']:
        if item['kind']!='measurements_and_events': continue
        with zipfile.ZipFile(raw/item['name']) as z:
            for member in z.namelist():
                match=pattern.search(Path(member).name)
                if not match: continue
                turbine=int(match.group('turbine'))
                if turbine not in range(1,7): raise ValueError('Invalid event turbine identifier')
                with z.open(member) as f: df=pd.read_csv(f,header=int(schema['header_row']),dtype=str,encoding='utf-8-sig')
                df.columns = df.columns.str.strip()
                local_schema = dict(schema, coverage_end=f"{item['year'] + 1}-01-01T00:00:00Z")
                frames.append(normalize_events(df, local_schema, turbine, item['name'] + '/' + member))
                coverage.add((item['year'], turbine))
    if coverage!={(y,t) for y in range(2016,2025) for t in range(1,7)}: raise ValueError(f'Event source coverage incomplete: {len(coverage)}/54')
    result=pd.concat(frames,ignore_index=True).sort_values(['turbine','start']); return result

def load_turbine(audit,turbine,sources,events,review,measurement_source="original",reference_directory=None):
    frames=[]; logs=[]
    for year in range(2016,2025):
        folder=audit/str(year)/f'turbine_{turbine}'; summary=json.loads((folder/'summary.json').read_text())
        if year in (2023, 2024):
            reports = ROOT / review.get('reference_reports_directory', 'reports/reference_checks')
            verify_reconstruction_evidence(summary, reports, turbine, year)
        headers = {spec['header'] for spec in sources.values()}
        raw = read_audited_measurements(
            folder / 'first_occurrence_measurements.csv.gz', sources
        )
        if measurement_source == 'reference' and year in (2023,2024):
            from scripts.compare_reconstruction import REFERENCE_CHECKSUMS
            path = reference_directory / f'Turbine_Data_Kelmarsh_{turbine}_{year}_reconstructed.csv'
            if digest(path) != REFERENCE_CHECKSUMS[(turbine,year)]:
                raise ValueError('Reference file checksum mismatch: '+str(path))
            reference, _, _, *_ = reconstruct(lambda: path.open('rb'), year)
            require_measurement_headers(reference.columns, headers, path)
            raw = reference.loc[:, reference.columns.isin(headers)]
        df=normalize(raw,sources); flags=pd.read_csv(folder/'timestamp_flags.csv.gz',index_col='timestamp'); flags.index=pd.to_datetime(flags.index,utc=True,format='mixed')
        ambiguous = ambiguity_mask(flags, independently_verified=year in (2023, 2024))
        df.loc[ambiguous.reindex(df.index, fill_value=True), :] = np.nan
        for name,spec in sources.items():
            original=pd.to_numeric(raw[spec['header']],errors='coerce') if spec['header'] in raw else pd.Series(np.nan,index=df.index)
            logs.append({'turbine':turbine,'year':year,'quantity':name,'raw_finite':int(np.isfinite(original).sum()),'retained_finite':int(df[name].notna().sum())})
        frames.append(df)
    frame=pd.concat(frames).sort_index()
    if frame.index.has_duplicates: raise ValueError('Duplicate timestamps across audited years')
    frame=align(frame,events,True,review.get('unlogged_generating_is_normal',False),review['timestamp_convention']); frame['fit_eligible']=False
    # Guard each fitting/calibration partition separately; no test events influence earlier partitions.
    lower=frame.index.min()
    for upper in [TRAIN_END,VALIDATION_END,SCALE_END,TEST_START]:
        mask=(frame.index>=lower)&(frame.index<upper-pd.Timedelta(days=14))
        local=frame.loc[mask]; frame.loc[mask,'fit_eligible']=training_guard(local,events[events.start<upper]).to_numpy()
        lower=upper
    return frame,logs

def build(raw,audit,review_path,output,terrain_path=None,terrain_source=None,terrain_datum=None,measurement_source="original",reference_directory=None,enable_sequence=False):
    if measurement_source not in {"original", "reference"}:
        raise ValueError("Unknown measurement source")
    if reference_directory is None:
        reference_directory = raw / "references"
    review=load_review(review_path,raw,audit)
    # Refuse stale results during a failed rebuild. Build in a separate directory and promote only on success.
    if output.exists() and (output/'manifest.json').exists(): raise ValueError('Output already contains a release; choose a new output or explicitly archive it')
    output.mkdir(parents=True,exist_ok=True)
    static=pd.read_csv(raw/'Kelmarsh_WT_static.csv',header=review['static_schema']['header_row']); static.columns=static.columns.str.strip()
    geometry=layout(static,review['static_schema'])
    if terrain_path:
        if review['static_schema']['elevation_datum'].startswith('Unknown'):
            raise ValueError('Terrain requires confirmed matching vertical datums')
        geometry = terrain_from_raster(geometry, terrain_path, terrain_source or '', terrain_datum)
    events=event_table(raw,review); events.to_csv(output/'events.csv.gz',index=False)
    frames={}; bundles={}; metrics=[]; omitted=[]; logs=[]; summaries=[]; failures=[]
    for turbine in range(1,7):
        print(f'Fitting turbine {turbine}',flush=True); e=events[events.turbine.eq(turbine)]
        f,log=load_turbine(audit,turbine,review['signal_sources'],e,review,measurement_source,reference_directory); logs.extend(log)
        models,comparison,missing=fit_turbine(f,enable_sequence=enable_sequence); metrics.extend(dict(turbine=turbine,**r) for r in comparison); omitted.extend(dict(turbine=turbine,**r) for r in missing)
        f=residuals(f,models); scale=residual_scale(f,models); f=scores(f,scale); threshold=calibrate(f); f=alarms(f,threshold)
        bundles[turbine]={'models':models,'scale':scale,'threshold':threshold,'sources':review['signal_sources']}
        summary,details,test_metrics=evaluate(f,e,turbine,models); summaries.append(summary); failures.extend(details); metrics.extend(test_metrics)
        f['turbine']=turbine; frames[turbine]=f
    fleet_reference(frames)
    # The same data path powers replay and live analysis; fitted models are trusted local assets only.
    joblib.dump(bundles,output/'models.joblib',compress=3)
    (output/'geometry.json').write_text(json.dumps(geometry,allow_nan=False))
    months=sorted(set(m for f in frames.values() for m in f.index.strftime('%Y-%m').unique()))
    (output/'months').mkdir(exist_ok=True)
    for month in months:
        start=pd.Timestamp(month+'-01',tz='UTC'); end=start+pd.offsets.MonthBegin()
        chunk=pd.concat([f.loc[(f.index>=start)&(f.index<end)].drop(columns=['fit_eligible']) for f in frames.values()]).sort_index()
        chunk.index.name='timestamp'; chunk.to_csv(output/'months'/f'{month}.csv.gz',compression='gzip',float_format='%.6g')
    pd.DataFrame(metrics).to_csv(output/'model_metrics.csv',index=False); pd.DataFrame(omitted).to_csv(output/'omitted_targets.csv',index=False)
    pd.DataFrame(logs).to_csv(output/'feature_disposition.csv',index=False); pd.DataFrame(summaries).to_csv(output/'evaluation.csv',index=False); pd.DataFrame(failures,columns=['turbine','failure_start','description','eligible','monitored_intervals','alarm_time','lead_days','detected','window_days']).to_csv(output/'failures.csv',index=False)
    (output/'thresholds.json').write_text(json.dumps({t:b['threshold'] for t,b in bundles.items()}))
    (output/'review.json').write_text(json.dumps(review,indent=2)); (output/'audit_status.json').write_text((audit/'run_status.json').read_text())
    # Write the readiness marker last; incomplete builds never masquerade as published results.
    (output/'manifest.json').write_text(json.dumps({'dataset':'Kelmarsh version 4, Zenodo 16807551','months':months,'test_start':str(TEST_START),'source_review_sha256':digest(review_path,'sha256'),'terrain_available':bool(geometry['terrain']),'provenance':'Real data after local source review; 2016–2022 scores retrospective, 2023–2024 held out','fleet_role':'Supplementary comparison; not part of calibrated individual alarm','reviewer':review['reviewer'],'measurement_source':measurement_source,'sequence_enabled':enable_sequence,'review_limitations':review.get('notes',''),'direction_convention_confirmed':review.get('directions_are_true_north_clockwise_from',False),'timestamp_convention':review['timestamp_convention'],'operating_state_basis':'Recorded event categories and explicitly reviewed candidate-normal assumption; not certified healthy'},indent=2))
    print(f'Release ready: {output}')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--raw',type=Path,default=ROOT/'data/raw'); p.add_argument('--audit',type=Path,default=ROOT/'data/audited/full'); p.add_argument('--review',type=Path,default=ROOT/'config/review.json'); p.add_argument('--output',type=Path,default=ROOT/'public/release'); p.add_argument('--terrain',type=Path); p.add_argument('--terrain-source'); p.add_argument('--terrain-datum'); p.add_argument('--measurement-source',choices=['original','reference'],default='original'); p.add_argument('--reference-directory',type=Path); p.add_argument('--enable-sequence',action='store_true'); a=p.parse_args(); build(a.raw,a.audit,a.review,a.output,a.terrain,a.terrain_source,a.terrain_datum,a.measurement_source,a.reference_directory,a.enable_sequence)
