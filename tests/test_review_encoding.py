"""Verify exact source header handling across operating system encodings."""
import json
from pathlib import Path

import pandas as pd
import pytest

from scripts.build_project import (
    read_audited_measurements,
    read_review_configuration,
    require_measurement_headers,
)
from source.features import normalize


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-8-sig'])
def test_configuration_preserves_degree_symbol(tmp_path, monkeypatch, encoding):
    """Reproduce a legacy Windows default and require explicit decoding."""
    path = tmp_path / 'review.json'
    expected = {'signal_sources': {'wind_direction': {'header': 'Wind direction (°)'}}}
    path.write_text(json.dumps(expected, ensure_ascii=False), encoding=encoding)
    original = Path.read_text

    def legacy_read(self, encoding=None, errors=None):
        return original(self, encoding=encoding or 'cp1252', errors=errors)

    monkeypatch.setattr(Path, 'read_text', legacy_read)
    assert read_review_configuration(path) == expected


def test_audited_measurements_keep_degree_columns(tmp_path):
    """An exact degree header must survive loading and normalisation."""
    path = tmp_path / 'measurements.csv.gz'
    frame = pd.DataFrame({
        'timestamp': ['2020-01-01 00:00:00+00:00'],
        'Wind direction (°)': [180.0],
        'Nacelle ambient temperature (°C)': [12.0],
        'Wind speed Sensor 1 (m/s)': [None],
    })
    frame.to_csv(path, index=False, compression='gzip', encoding='utf-8')
    sources = {
        'wind_direction': {'header': 'Wind direction (°)'},
        'ambient_temperature': {'header': 'Nacelle ambient temperature (°C)'},
        'wind_speed': {'header': 'Wind speed Sensor 1 (m/s)'},
    }
    result = normalize(read_audited_measurements(path, sources), sources)
    assert result.wind_direction.iloc[0] == 180.0
    assert result.ambient_temperature.iloc[0] == 12.0
    assert result.wind_speed.isna().all()


def test_missing_reviewed_header_fails_explicitly(tmp_path):
    """A corrupted name must not silently become an empty sensor."""
    path = tmp_path / 'measurements.csv.gz'
    frame = pd.DataFrame({
        'timestamp': ['2020-01-01 00:00:00+00:00'],
        'Wind direction (°)': [180.0],
    })
    frame.to_csv(path, index=False, compression='gzip', encoding='utf-8')
    sources = {'wind_direction': {'header': 'Wind direction (Â°)'}}
    with pytest.raises(ValueError, match='Missing reviewed measurement headers'):
        read_audited_measurements(path, sources)


def test_reference_header_check_rejects_missing_column():
    """Reference measurements must have the same reviewed source names."""
    with pytest.raises(ValueError, match='Missing reviewed measurement headers'):
        require_measurement_headers(['Power (kW)'], {'Wind direction (°)'}, 'reference')
