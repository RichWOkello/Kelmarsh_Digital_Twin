import hashlib
import json
import zipfile
import pandas as pd
from scripts import run_audit

def test_end_to_end_verified_archive(tmp_path, monkeypatch):
    raw = tmp_path / 'raw'
    raw.mkdir()
    output = tmp_path / 'output'
    metadata = raw / 'Kelmarsh_WT_dataSignalMapping.csv'
    metadata.write_text('Signal,Unit\nPower,kWh\n')
    static = raw / 'Kelmarsh_WT_static.csv'
    static.write_text('Turbine,Latitude\n1,52.4\n')
    archive = raw / 'test.zip'
    with zipfile.ZipFile(archive, 'w') as f:
        f.writestr(
            'Turbine_Data_Kelmarsh_1_test.csv',
            '# Date and time,Power (kW),Energy Export (kWh),\n2022-01-01 00:00,1200,200,\n')
        f.writestr('Status_Kelmarsh_1_test.csv', 'Event\nFixture\n')

    def entry(path, kind, **kw):
        return dict(name=path.name, md5=hashlib.md5(path.read_bytes()).hexdigest(), kind=kind, **kw)
    monkeypatch.setattr(
        run_audit,
        'manifest',
        lambda: {'files': [entry(metadata, 'metadata'), entry(static, 'metadata'), entry(archive, 'measurements_and_events', year=2022)]})
    status = run_audit.run(raw, output, [2022], [1], 2)
    assert status['completed_turbine_years'] == 1 and (not status['training_approved'])
    assert status['status'] == 'audit_generated_review_required'
    assert len(pd.read_csv(output / 'event_member_inventory.csv')) == 1
    assert (output / '2022/turbine_1/first_occurrence_measurements.csv.gz').is_file()
    assert 'manual_review_required' in (output / 'mapping_review.csv').read_text()
    assert json.loads((output / '2022/turbine_1/energy_summary.json').read_text())['mean_absolute_residual'] == 0

def test_missing_source_stops_approval(tmp_path):
    status = run_audit.run(tmp_path / 'raw', tmp_path / 'output', [2023], [1])
    assert status['status'] == 'incomplete' and (not status['training_approved'])

def test_reconstruction_comparison():
    from scripts.compare_reconstruction import compare_tables, REFERENCE_CHECKSUMS
    a = pd.DataFrame(
        {'Power': ['1', None, '3']},
        index=pd.date_range('2023-01-01', periods=3, freq='10min', tz='UTC'))
    assert compare_tables(a, a.copy())['identical']
    b = a.copy()
    b.iloc[1, 0] = '5'
    assert compare_tables(a, b)['differing_cells_by_column'] == {'Power': 1}
    assert not compare_tables(a, b.iloc[:2])['identical']
    assert len(REFERENCE_CHECKSUMS) == 12 and all((len(v) == 32 for v in REFERENCE_CHECKSUMS.values()))
