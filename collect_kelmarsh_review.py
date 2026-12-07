"""Collect compact source review evidence without altering the project."""
import csv
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path


def collect_events(raw_directory):
    """Count original event descriptions and interval defects by source."""
    categories = Counter()
    sources = []
    for archive in sorted(raw_directory.glob('Kelmarsh_SCADA_*.zip')):
        with zipfile.ZipFile(archive) as original:
            for member in original.namelist():
                name = Path(member).name
                if not re.match(r'^Status_Kelmarsh_[1-6](?:_|\.)', name):
                    continue
                with original.open(member) as stream:
                    text = io.TextIOWrapper(stream, encoding='utf-8-sig', newline='')
                    header = None
                    for number, line in enumerate(text):
                        if line.lstrip().startswith('Timestamp start,'):
                            header = next(csv.reader([line]))
                            break
                    if header is None:
                        sources.append({'archive': archive.name, 'member': member,
                                        'error': 'Event header not found'})
                        continue
                    fields = [field.strip() for field in header]
                    reader = csv.DictReader(text, fieldnames=fields)
                    counts = Counter()
                    for row in reader:
                        counts['rows'] += 1
                        start = (row.get('Timestamp start') or '').strip()
                        end = (row.get('Timestamp end') or '').strip()
                        missing_start = start.lower() in ('', '-', 'nan', 'nat')
                        missing_end = end.lower() in ('', '-', 'nan', 'nat')
                        counts['missing_start'] += int(missing_start)
                        counts['missing_end'] += int(missing_end)
                        key = tuple((row.get(field) or '').strip() for field in (
                            'Code', 'Status', 'Message', 'Service contract category', 'IEC category'
                        ))
                        categories[key + (str(missing_end),)] += 1
                    sources.append({'archive': archive.name, 'member': member,
                                    'header_row': number, 'columns': fields, **counts})
    result = io.StringIO()
    writer = csv.writer(result)
    writer.writerow(['code', 'status', 'message', 'service_contract_category',
                     'international_electrotechnical_commission_category', 'missing_end', 'count'])
    for key, count in sorted(categories.items()):
        writer.writerow([*key, count])
    return sources, result.getvalue()


def collect(root):
    """Package existing review reports and original event summaries."""
    output = root / 'Kelmarsh_Final_Review_Evidence.zip'
    audit = root / 'data' / 'audited' / 'full'
    if not (audit / 'run_status.json').is_file():
        raise FileNotFoundError('Run this from the project folder after the full audit.')
    files = set(audit.glob('*.csv')) | set(audit.glob('*.json'))
    for name in ('summary.json', 'energy_summary.json', 'energy_daily.csv',
                 'voltage_status.json', 'wind_monthly_identity.csv'):
        files.update(audit.rglob(name))
    for directory in ('reports/reference_checks', 'reports/source_review'):
        files.update(path for path in (root / directory).rglob('*') if path.is_file())
    for name in ('config/review.json', 'config/review.example.json', 'reports/signal_candidates.json'):
        path = root / name
        if path.is_file():
            files.add(path)
    print('Summarising original event files...', flush=True)
    sources, categories = collect_events(root / 'data' / 'raw')
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as package:
        for path in sorted(files):
            package.write(path, path.relative_to(root).as_posix())
        package.writestr('event_source_inventory.json', json.dumps(sources, indent=2))
        package.writestr('event_category_counts.csv', categories)
    print(f'Event sources inspected: {len(sources)}')
    print(f'Existing reconstruction reports included: {len(list((root / "reports/reference_checks").glob("*.json")))}')
    print(f'Review evidence saved: {output}')


if __name__ == '__main__':
    collect(Path.cwd())
