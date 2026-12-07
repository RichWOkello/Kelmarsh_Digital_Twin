"""Fabricated miniature fixtures test code only; never used as wind farm data."""
import io
import hashlib
import pandas as pd
import numpy as np
import pytest
from source.data_audit import reconstruct, time_grid, signal_audit, energy_audit, wind_audit, mapping_candidates, voltage_audit
from source.acquisition import verified, manifest

def stream(text):
    return lambda: io.BytesIO(text.encode())

def test_leap_year_grid():
    assert len(time_grid(2024)) == 52704
    assert len(time_grid(2023)) == 52560

def test_first_occurrence_and_later_blank_across_chunks():
    s = 'metadata\n# Date and time,Power (kW),Wind speed (m/s),\n2023-01-01 00:00:00,1200,8,\n2023-01-01 00:10:00,600,6,\n2023-01-01 00:00:00,NaN,NaN,\n'
    frame, flags, summary, *_ = reconstruct(stream(s), 2023, 2)
    assert frame.iloc[0, 0] == '1200'
    assert summary['duplicate_rows'] == 1 and summary['blocks'] == 2
    assert flags.iloc[0].timestamp_copies == 2
    assert summary['conflicting_rows'] == 0

def test_conflict_within_chunk_and_missing_first():
    s = '# Date and time,Power (kW),Wind speed (m/s),\n2023-01-01 00:00:00,NaN,8,\n2023-01-01 00:00:00,500,9,\n'
    frame, flags, summary, *_ = reconstruct(stream(s), 2023, 10)
    assert pd.isna(frame.iloc[0, 0])
    assert summary['conflicting_rows'] == 1 and flags.iloc[0].conflicting_copies == 1

def test_multiple_later_rows_and_identical_copy():
    s = '# Date and time,Power (kW),Wind speed (m/s),\n2022-01-01 00:00:00,500,8,\n2022-01-01 00:00:00,500,8,\n2022-01-01 00:00:00,600,8,\n'
    _, _, summary, *_ = reconstruct(stream(s), 2022, 10)
    assert summary['duplicate_rows'] == 2 and summary['later_populated_rows'] == 2 and (summary['conflicting_rows'] == 1)

def test_invalid_outside_and_off_grid():
    s = '# Date and time,Power (kW),Wind speed (m/s),\nwrong,1,1,\n2021-01-01 00:00,1,1,\n2022-01-01 00:05,1,1,\n2022-01-01 00:10,1,1,\n'
    _, _, summary, missing, invalid, *_ = reconstruct(stream(s), 2022, 2)
    assert summary['invalid_timestamp_rows'] == 3 and len(missing) == 52559
    assert {x['reason'] for x in invalid} == {'unparseable', 'outside_year', 'off_grid'}

def test_header_rejects_duplicate():
    with pytest.raises(ValueError):
        reconstruct(stream('# Date and time,Power (kW),Power (kW),\n'), 2022)

def test_freeze_not_across_gap_and_range():
    index = pd.date_range('2022-01-01', periods=8, freq='10min', tz='UTC').delete(3)
    frame = pd.DataFrame({'Wind speed (m/s)': [8, 8, 8, 8, 8, 8, -15]}, index=index)
    summary, issues = signal_audit(frame, freeze_length=4)
    assert summary.iloc[0].frozen_intervals == 0
    assert summary.iloc[0].outside_range == 1
    assert issues.iloc[0].flag == 'outside_screening_range'

def test_signal_onset_and_frozen_run():
    index = pd.date_range('2022-01-01', periods=9, freq='10min', tz='UTC')
    frame = pd.DataFrame({'Power (kW)': [None, 5, 5, 5, 5, 5, 5, None, 6]}, index=index)
    summary, issues = signal_audit(frame)
    assert summary.iloc[0].before_first_observation == 1
    assert summary.iloc[0].missing_within_observed_span == 1
    assert summary.iloc[0].frozen_intervals == 6

def test_energy_units_and_complete_day():
    index = pd.date_range('2022-01-01', periods=144, freq='10min', tz='UTC')
    frame = pd.DataFrame({'Power (kW)': 1200, 'Energy Export (kWh)': 200}, index=index)
    result, days = energy_audit(frame)
    assert result['mean_absolute_residual'] == 0 and result['complete_days'] == 1
    assert days.iloc[0].difference == 0
    assert 'not_tested' in energy_audit(frame.rename(columns={'Power (kW)': 'Power (W)'}))[0]['status']

def test_wind_identity_excludes_negative_sentinel():
    index = pd.date_range('2018-01-01', periods=2, freq='10min', tz='UTC')
    frame = pd.DataFrame(
        {'Wind speed (m/s)': [8, 8], 'Wind speed Sensor 1 (m/s)': [10, 10], 'Wind speed Sensor 2 (m/s)': [6, -15]},
        index=index)
    result = wind_audit(frame).iloc[0]
    assert result.paired_intervals == 1 and bool(result.near_average) and (not bool(result.near_sensor_two))

def test_mapping_requires_review():
    result = mapping_candidates(['Power (kW)', 'Rotor speed (rpm)'], [['Power', 'kWh']])
    assert result[0]['mapping_candidate_rows'] == '1' and result[0]['review_status'] == 'manual_review_required'
    assert result[1]['review_status'] == 'no_exact_mapping_match'

def test_voltage_ratio():
    index = pd.date_range('2016-01-01', periods=2, freq='10min', tz='UTC')
    frame = pd.DataFrame(
        {'Grid voltage (V)': [400, 230], 'Voltage L1 (V)': 230, 'Voltage L2 (V)': 230, 'Voltage L3 (V)': 230},
        index=index)
    result, _ = voltage_audit(frame)
    assert bool(result.iloc[0].near_root_three) and bool(result.iloc[1].near_one)

def test_checksum_and_version(tmp_path):
    p = tmp_path / 'test'
    p.write_bytes(b'fixture')
    assert verified(p, {'md5': hashlib.md5(b'fixture').hexdigest()})
    assert not verified(p, {'md5': 'bad'})
    assert len([x for x in manifest()['files'] if 'year' in x]) == 9
