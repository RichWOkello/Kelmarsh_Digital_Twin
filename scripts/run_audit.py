"""Run a reproducible, read-only audit of checksum-verified yearly archives."""
import argparse
import csv
import json
import re
import zipfile
from pathlib import Path
import pandas as pd
from source.acquisition import ROOT,manifest,verified
from source.data_audit import reconstruct,signal_audit,mapping_candidates,energy_audit,wind_audit,voltage_audit,energy_interval_residuals


def run(raw, output, years, turbine_ids, chunk_size=10000):
    raw,output=Path(raw),Path(output)
    output.mkdir(parents=True,exist_ok=True)
    # Prevent stale successful output from being mistaken for this run.
    (output/'run_status.json').write_text(json.dumps({'status':'in_progress_or_interrupted','training_approved':False},indent=2))
    entries=manifest()['files']; file_status=[]; mapping_rows=[]; metadata_ok=True
    for item in entries:
        if item['kind']!='metadata': continue
        path=raw/item['name']; ok=verified(path,item)
        metadata_ok &= ok
        file_status.append({'file':item['name'],'checksum_verified':ok})
        if ok and 'Mapping' in item['name']:
            with path.open(encoding='utf-8-sig',newline='') as f: mapping_rows=list(csv.reader(f))
    # Preserve the full metadata for human review, not a guessed schema.
    if metadata_ok:
        for item in entries:
            if item['kind']=='metadata' and item['name'].endswith('.csv'):
                (output/item['name']).write_bytes((raw/item['name']).read_bytes())
    summaries=[]; signals=[]; mapping=[]; events=[]; errors=[]; seen=set()
    for item in entries:
        year=item.get('year')
        if year not in years: continue
        path=raw/item['name']; ok=verified(path,item)
        file_status.append({'file':item['name'],'checksum_verified':ok})
        if not ok:
            errors.append({'file':item['name'],'error':'missing or checksum mismatch'}); continue
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if member.is_dir(): continue
                name=Path(member.filename).name
                if not name.lower().endswith('.csv'): continue
                match=re.search(r'Turbine_Data_Kelmarsh_(\d+)(?:_|\.|$)',name,re.I)
                if not match:
                    events.append({'year':year,'archive':path.name,'member':member.filename,'uncompressed_bytes':member.file_size,'classification':'not interpreted; event alignment is Stage 2'}); continue
                turbine=int(match.group(1))
                if turbine not in turbine_ids: continue
                key=(year,turbine)
                if key in seen:
                    errors.append({'file':member.filename,'error':'multiple measurement members for turbine-year'}); continue
                seen.add(key)
                print(f'Auditing turbine {turbine}, {year}: {name}',flush=True)
                target=output/f'{year}'/f'turbine_{turbine}'; target.mkdir(parents=True,exist_ok=True)
                try:
                    data,flags,summary,missing,invalid,blocks,preamble=reconstruct(lambda:archive.open(member),year,chunk_size)
                    summary.update(turbine=turbine,archive=path.name,member=member.filename)
                    inventory,issues=signal_audit(data)
                    inventory['year']=year; inventory['turbine']=turbine
                    candidates=mapping_candidates(data.columns,mapping_rows)
                    mapping.extend(dict(x,year=year,turbine=turbine) for x in candidates)
                    energy,days=energy_audit(data); summary['energy_status']=energy['status']
                    wind=wind_audit(data); voltage,voltage_status=voltage_audit(data)
                    summary['wind_test_available']=not wind.empty; summary['voltage_status']=voltage_status['status']
                    # Original strings and missingness are retained, no model features selected yet.
                    data.to_csv(target/'first_occurrence_measurements.csv.gz',compression='gzip')
                    flags.to_csv(target/'timestamp_flags.csv.gz',compression='gzip')
                    issues.to_csv(target/'signal_flag_runs.csv.gz',index=False,compression='gzip')
                    inventory.to_csv(target/'signal_inventory.csv',index=False)
                    pd.DataFrame({'missing_timestamp':missing}).to_csv(target/'missing_intervals.csv',index=False)
                    pd.DataFrame(invalid,columns=['source_line','raw_timestamp','reason']).to_csv(target/'invalid_timestamps.csv',index=False)
                    pd.DataFrame({'restart_source_line':blocks}).to_csv(target/'block_restarts.csv',index=False)
                    (target/'source_preamble.txt').write_text('\n'.join(preamble),encoding='utf-8')
                    (target/'energy_summary.json').write_text(json.dumps(energy,indent=2,default=str))
                    days.to_csv(target/'energy_daily.csv'); energy_interval_residuals(data).to_csv(target/'energy_interval_residuals.csv.gz',compression='gzip'); wind.to_csv(target/'wind_monthly_identity.csv')
                    voltage.to_csv(target/'voltage_flags.csv.gz',compression='gzip')
                    (target/'voltage_status.json').write_text(json.dumps(voltage_status,indent=2))
                    summary['published_expected_raw_rows'] = {2016:52416,2023:2174760,2024:2174904}.get(year,52704 if year==2020 else 52560)
                    summary['published_expected_unique_rows'] = 52416 if year==2016 else summary['expected_grid_rows']
                    summary['published_inventory_counts_match'] = summary['raw_rows']==summary['published_expected_raw_rows'] and summary['unique_grid_rows']==summary['published_expected_unique_rows']
                    (target/'summary.json').write_text(json.dumps(summary,indent=2))
                    summaries.append(summary); signals.append(inventory)
                except Exception as exc:
                    errors.append({'file':member.filename,'error':f'{type(exc).__name__}: {exc}'})
                    print('AUDIT ERROR:',exc,flush=True)
    expected={(y,t) for y in years for t in turbine_ids}
    completed={(s['year'],s['turbine']) for s in summaries}
    pd.DataFrame(file_status).to_csv(output/'source_verification.csv',index=False)
    pd.DataFrame(summaries).to_csv(output/'file_inventory.csv',index=False)
    pd.DataFrame(events).to_csv(output/'event_member_inventory.csv',index=False)
    pd.DataFrame(errors,columns=['file','error']).to_csv(output/'errors.csv',index=False)
    pd.DataFrame(mapping).to_csv(output/'mapping_review.csv',index=False)
    if signals:
        all_signals=pd.concat(signals,ignore_index=True)
        all_signals.to_csv(output/'signal_availability.csv',index=False)
        # First actual finite observation across scanned years, not proof of commissioning date.
        present=all_signals[all_signals.finite_numeric>0]
        onset=present.groupby(['turbine','signal'],as_index=False).agg(first_observed=('first_finite','min'),last_observed=('last_finite','max'),finite_intervals=('finite_numeric','sum'))
        onset.to_csv(output/'observed_signal_onsets.csv',index=False)
    status={'status':'audit_generated_review_required' if not errors and expected==completed and metadata_ok else 'incomplete', 'requested_turbine_years':len(expected),'completed_turbine_years':len(completed),'metadata_verified':metadata_ok,'missing_turbine_years':sorted(expected-completed),'error_count':len(errors),'training_approved':False,'reason':'Manual signal mapping, units, static geometry, anomalies and reconstruction review required. Stage 2 not started.'}
    (output/'run_status.json').write_text(json.dumps(status,indent=2))
    print(json.dumps(status,indent=2)); return status


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--years',nargs='+',type=int,choices=range(2016,2025),default=[2016])
    parser.add_argument('--turbines',nargs='+',type=int,choices=range(1,7),default=list(range(1,7)))
    parser.add_argument('--raw',default=str(ROOT/'data/raw'))
    parser.add_argument('--output',default=str(ROOT/'data/audited'))
    parser.add_argument('--chunk-size',type=int,default=10000)
    args=parser.parse_args()
    status=run(args.raw,args.output,args.years,args.turbines,args.chunk_size)
    if status['status']=='incomplete': raise SystemExit(2)

if __name__=='__main__': main()
