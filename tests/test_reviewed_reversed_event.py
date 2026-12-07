"""Test the narrow exception using the uploaded original event record."""
from pathlib import Path

import pandas as pd
import pytest

from source.events import (
    REVIEWED_REVERSED_BASIS,
    REVIEWED_REVERSED_SOURCE,
    align,
    normalize_events,
    training_guard,
)


def reviewed_record():
    """Load the preserved diagnostic record and recover its source row index."""
    root = Path(__file__).resolve().parents[1]
    path = root / 'reports/reviewed_reversed_event_original.csv'
    raw = pd.read_csv(path, dtype=str)
    raw.index = raw.source_data_row.astype(int) - 1
    schema = {
        'start': 'Timestamp start',
        'end': 'Timestamp end',
        'code': 'Code',
        'description': 'Message',
        'code_categories': {'0': 'normal'},
        'classification_policy': 'recorded_status_and_category',
        'coverage_end': '2017-01-01T00:00:00Z',
    }
    return raw, schema


def test_reviewed_record_is_retained_as_uncertain():
    """Retain the original record and label the bounds as an exclusion."""
    raw, schema = reviewed_record()
    original = raw.copy(deep=True)
    result = normalize_events(raw, schema, 2, REVIEWED_REVERSED_SOURCE)
    row = result.iloc[0]
    assert row.category == 'unknown'
    assert row.start == pd.Timestamp('2016-10-10 13:07:00Z')
    assert row.end == pd.Timestamp('2016-10-10 13:43:49Z')
    assert row.endpoint_basis == REVIEWED_REVERSED_BASIS
    assert row.description == 'Manual stop - on site'
    pd.testing.assert_frame_equal(raw, original)


@pytest.mark.parametrize('change', ['source', 'turbine', 'code', 'row'])
def test_other_reversed_records_still_fail(change):
    """Do not accept other reversed intervals through this exception."""
    raw, schema = reviewed_record()
    source = REVIEWED_REVERSED_SOURCE
    turbine = 2
    if change == 'source':
        source = 'different archive'
    elif change == 'turbine':
        turbine = 3
    elif change == 'code':
        raw['Code'] = '21'
    else:
        raw.index = [1623]
    with pytest.raises(ValueError, match='Invalid event intervals'):
        normalize_events(raw, schema, turbine, source)


@pytest.mark.parametrize('convention', ['start', 'end'])
def test_uncertain_interval_excluded(convention):
    """Exclude every overlapping interval and preserve the maintenance buffer."""
    raw, schema = reviewed_record()
    events = normalize_events(raw, schema, 2, REVIEWED_REVERSED_SOURCE)
    times = pd.date_range('2016-10-10 12:50', periods=9, freq='10min', tz='UTC')
    frame = pd.DataFrame(
        {'wind_speed': 8.0, 'power': 800.0, 'rotor_speed': 10.0}, index=times
    )
    aligned = align(frame, events, True, True, convention)
    first = '2016-10-10 13:00' if convention == 'start' else '2016-10-10 13:10'
    last = '2016-10-10 13:40' if convention == 'start' else '2016-10-10 13:50'
    expected = pd.date_range(first, last, freq='10min', tz='UTC')
    assert aligned.index[aligned.state.eq('unknown')].equals(expected)
    assert not aligned.loc[expected, 'eligible'].any()
    assert not training_guard(aligned, events).any()
