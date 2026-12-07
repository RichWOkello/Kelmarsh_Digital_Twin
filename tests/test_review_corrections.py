"""Review checks using artificial software fixtures, not operational measurements."""
import numpy as np
import pandas as pd
import pytest

from source.sequence_model import window_rows
from source.model_training import rank_candidates
from scripts.compare_evaluations import compare_tables


def artificial_windows():
    """Construct a deterministic ten-minute sequence for window boundary checks."""
    index = pd.date_range('2021-01-01', periods=8, freq='10min', tz='UTC')
    return pd.DataFrame({
        'wind_speed': np.arange(8, dtype=float),
        'wind_direction': 270.0,
        'ambient_temperature': 15.0,
        'pitch_a': 1.0,
        'fit_eligible': True,
    }, index=index)


def test_windows_are_causal_and_have_expected_shape():
    frame = artificial_windows()
    windows, ends = window_rows(frame, True, 3)
    assert windows.shape == (6, 3, 5)
    assert ends.tolist() == [2, 3, 4, 5, 6, 7]
    np.testing.assert_array_equal(windows[0, :, 0], [0, 1, 2])
    earlier, _ = window_rows(frame.iloc[:5], True, 3)
    np.testing.assert_array_equal(windows[:3], earlier)


def test_windows_do_not_cross_gaps_or_unhealthy_rows():
    frame = artificial_windows().drop(artificial_windows().index[3])
    frame.iloc[4, frame.columns.get_loc('fit_eligible')] = False
    _, ends = window_rows(frame, False, 3, frame.fit_eligible)
    assert ends.tolist() == [2]


def test_windows_do_not_fill_missing_inputs():
    frame = artificial_windows()
    frame.iloc[2, frame.columns.get_loc('wind_speed')] = np.nan
    _, ends = window_rows(frame, True, 3)
    assert ends.tolist() == [5, 6, 7]


def test_shared_validation_rows_and_simpler_winner():
    validation = artificial_windows().assign(temperature=10.0)
    simple = pd.Series(10.0, index=validation.index)
    recurrent = pd.Series([np.nan, np.nan, 11, 11, 11, 11, 11, 11], index=validation.index)
    candidates = [('gradient boosting', object(), True),
                  ('long short-term memory network', object(), True)]
    selected, records = rank_candidates('temperature', validation, candidates,
                                        [simple, recurrent], [{}, {}], 3)
    assert [record['rows'] for record in records] == [6, 6]
    assert selected['name'] == 'gradient boosting'
    assert [record['selected'] for record in records] == [True, False]


def test_comparison_preserves_missing_records():
    original = pd.DataFrame({'turbine': [1, 2], 'error': [1.0, 2.0]})
    reference = pd.DataFrame({'turbine': [1, 3], 'error': [1.0, 3.0]})
    comparison = compare_tables(original, reference, ['turbine'])
    assert comparison['_merge'].astype(str).tolist() == ['both', 'left_only', 'right_only']
    assert comparison.loc[0, 'error_original'] == comparison.loc[0, 'error_reference']


def test_comparison_rejects_duplicate_keys():
    original = pd.DataFrame({'turbine': [1, 1], 'error': [1, 2]})
    with pytest.raises(pd.errors.MergeError):
        compare_tables(original, original, ['turbine'])


def test_terrain_rejects_missing_grid_values(tmp_path):
    """Use a small artificial raster to check that missing elevations cannot pass."""
    import rasterio
    from rasterio.transform import from_origin
    from source.geometry import terrain_from_raster

    geometry = {
        'origin': [400000.0, 300000.0, 100.0],
        'elevation_datum': 'test fixture',
        'turbines': [{'x': 0.0, 'z': 0.0, 'elevation': 0.0}],
        'terrain': None,
    }
    path = tmp_path / 'test_raster.tif'
    values = np.full((60, 60), 100.0, dtype=np.float32)
    values[0:20, :] = -9999
    with rasterio.open(path, 'w', driver='GTiff', width=60, height=60,
                       count=1, dtype='float32', crs='EPSG:27700',
                       transform=from_origin(399700, 300300, 10, 10),
                       nodata=-9999) as dataset:
        dataset.write(values, 1)
    with pytest.raises(ValueError, match='missing coverage'):
        terrain_from_raster(geometry, path, 'test fixture', 'test fixture')
    assert geometry['terrain'] is None
