"""Find invalid event intervals without modifying the original records."""
import json
import re
import zipfile
from pathlib import Path

import pandas as pd

from source.events import reviewed_event_categories


def inspect_intervals(raw, schema, coverage_end):
    """Reproduce the current endpoint policy and identify its rejected rows."""
    start = pd.to_datetime(
        raw[schema['start']], utc=True, errors='coerce', format='mixed'
    )
    end = pd.to_datetime(
        raw[schema['end']], utc=True, errors='coerce', format='mixed'
    )
    source_end = raw[schema['end']].fillna('').str.strip()
    missing = source_end.str.lower().isin(['', '-', 'nan', 'nat'])
    category = reviewed_event_categories(raw, schema)
    recovery = pd.DatetimeIndex(start[category.eq('normal') & start.notna()].sort_values())
    informational = raw['Status'].fillna('').str.strip().eq('Informational')
    effective_end = end.copy()
    effective_end.loc[missing & informational] = start.loc[missing & informational]
    for index in raw.index[missing & ~informational & start.notna()]:
        position = recovery.searchsorted(start.loc[index], side='right')
        if position < len(recovery):
            effective_end.loc[index] = min(recovery[position], coverage_end)
        else:
            effective_end.loc[index] = coverage_end
    reason = pd.Series('', index=raw.index, dtype=object)
    reason.loc[start.isna()] = 'Missing or unparseable start'
    reason.loc[end.isna() & ~missing] = 'Unparseable recorded end'
    reason.loc[effective_end.isna() & reason.eq('')] = 'No usable effective end'
    reason.loc[end.lt(start)] = 'Recorded end earlier than start'
    reason.loc[missing & effective_end.lt(start)] = 'Inferred end earlier than start'
    invalid = reason.ne('')
    result = raw.loc[invalid].copy()
    result.insert(0, 'source_data_row', result.index + 1)
    result['parsed_start'] = start.loc[invalid].astype(str)
    result['parsed_recorded_end'] = end.loc[invalid].astype(str)
    result['effective_end'] = effective_end.loc[invalid].astype(str)
    result['provisional_category'] = category.loc[invalid]
    result['reason'] = reason.loc[invalid]
    return result


def main():
    """Read only status members from the nine local annual archives."""
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / 'config/source_manifest.json').read_text())
    review = json.loads((root / 'config/review.json').read_text(encoding='utf-8-sig'))
    schema = review['event_schema']
    if schema.get('classification_policy') != 'recorded_status_and_category':
        raise ValueError('This diagnostic requires the training readiness patch.')
    pattern = re.compile(schema['member_pattern'], re.I)
    problems = []
    inventory = []
    for item in manifest['files']:
        if item['kind'] != 'measurements_and_events':
            continue
        year = item['year']
        coverage_end = pd.Timestamp(f'{year + 1}-01-01T00:00:00Z')
        with zipfile.ZipFile(root / 'data/raw' / item['name']) as archive:
            for member in archive.namelist():
                match = pattern.search(Path(member).name)
                if not match:
                    continue
                with archive.open(member) as stream:
                    raw = pd.read_csv(stream, header=int(schema['header_row']),
                                      dtype=str, encoding='utf-8-sig')
                raw.columns = raw.columns.str.strip()
                invalid = inspect_intervals(raw, schema, coverage_end)
                invalid.insert(0, 'member', member)
                invalid.insert(0, 'archive', item['name'])
                problems.append(invalid)
                inventory.append({'year': year, 'turbine': int(match.group('turbine')),
                                  'rows': len(raw), 'invalid': len(invalid)})
                print(f'{year} turbine {match.group("turbine")}: '
                      f'{len(invalid)} invalid of {len(raw)} entries', flush=True)
    if not inventory:
        raise ValueError('No event sources found.')
    destination = root / 'reports'
    destination.mkdir(exist_ok=True)
    combined = pd.concat(problems, ignore_index=True)
    combined.to_csv(destination / 'invalid_event_intervals.csv', index=False)
    pd.DataFrame(inventory).to_csv(destination / 'event_interval_diagnostic_summary.csv', index=False)
    print(f'Inspected {len(inventory)} sources; {len(combined)} invalid entries.')
    print(combined['reason'].value_counts().to_string())
    print('Reports written to reports/invalid_event_intervals.csv and '
          'reports/event_interval_diagnostic_summary.csv')


if __name__ == '__main__':
    main()
