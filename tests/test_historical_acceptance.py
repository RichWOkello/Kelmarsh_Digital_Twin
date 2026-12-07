"""Exercise review decisions using artificial software fixtures only."""
import json
import pandas as pd
import pytest
from scripts.build_project import ambiguity_mask, verify_reconstruction_evidence
from scripts.compare_reconstruction import REFERENCE_CHECKSUMS
from source.events import normalize_events


def test_reference_evidence_accepts_matching_populated_duplicates(tmp_path):
    summary = dict(year=2023, turbine=1, raw_rows=2174760,
                   unique_grid_rows=52560, blocks=81, missing_grid_rows=0,
                   invalid_timestamp_rows=0, conflicting_rows=0,
                   published_inventory_counts_match=True,
                   reconstruction_matches_published_pattern=False)
    report = dict(year=2023, turbine=1, identical=True,
                  reference_checksum_verified=True,
                  reference_checksum=REFERENCE_CHECKSUMS[(1, 2023)],
                  compared_rows=52560, compared_columns=311,
                  differing_cells_by_column={})
    path = tmp_path / '2023_turbine_1.json'
    path.write_text(json.dumps(report))
    verify_reconstruction_evidence(summary, tmp_path, 1, 2023)
    report['identical'] = False
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='Reconstruction evidence failed'):
        verify_reconstruction_evidence(summary, tmp_path, 1, 2023)


def test_verified_duplicates_do_not_hide_conflicts():
    flags = pd.DataFrame({'later_populated_copies': [2, 2, 0],
                          'conflicting_copies': [0, 1, 0]})
    assert ambiguity_mask(flags, True).tolist() == [False, True, False]
    assert ambiguity_mask(flags, False).tolist() == [True, True, False]


def test_missing_event_end_preserves_uncertainty():
    raw = pd.DataFrame({
        'start': ['2023-01-01 00:00', '2023-01-01 00:10', '2023-01-01 01:00'],
        'end': ['-', '-', '-'],
        'code': ['100130', '1800', '0'],
        'Status': ['Informational', 'Stop', 'Informational'],
        'IEC category': ['Full Performance', 'Forced outage', 'Full Performance'],
        'Service contract category': ['', 'Electrical error (24)', 'System OK (32)'],
    })
    schema = dict(start='start', end='end', code='code', description='',
                  code_categories={}, classification_policy='recorded_status_and_category',
                  coverage_end='2024-01-01T00:00:00Z')
    result = normalize_events(raw, schema, 1, 'fixture')
    assert result.category.tolist() == ['notice', 'unknown', 'notice']
    assert result.end.iloc[0] == result.start.iloc[0]
    assert result.end.iloc[1] == result.start.iloc[2]
    assert 'actual end unknown' in result.endpoint_basis.iloc[1]
