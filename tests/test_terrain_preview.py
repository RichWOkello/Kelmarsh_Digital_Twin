"""Verify exploratory terrain installation using artificial software test fixtures."""
import json

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from scripts.install_terrain_preview import install_preview
from source.terrain_overlay import load_geometry


def setup_fixture(tmp_path, difference):
    """Write a small artificial geographic raster and six artificial positions."""
    release = tmp_path / 'release'
    release.mkdir()
    geometry = {
        'origin': [472000, 278500, 100],
        'elevation_datum': 'Unknown publisher reference',
        'terrain': None,
        'turbines': [
            {'turbine': number, 'x': number * 10, 'z': number * 10,
             'elevation': 10, 'hub_height': 68.5 if number in (3, 6) else 78.5}
            for number in range(1, 7)
        ],
    }
    (release / 'geometry.json').write_text(json.dumps(geometry), encoding='utf-8')
    tile = tmp_path / 'artificial.tif'
    with rasterio.open(tile, 'w', driver='GTiff', width=800, height=800,
                       count=1, dtype='float32', crs='EPSG:27700',
                       transform=from_origin(471600, 278900, 1, 1),
                       nodata=-9999) as raster:
        raster.write(np.full((800, 800), 110 + difference, dtype='float32'), 1)
    return release, tile, geometry


def test_preview_preserves_publisher_reference_and_positions(tmp_path):
    """Install a mesh without changing the source geometry or claiming a datum."""
    release, tile, geometry = setup_fixture(tmp_path, -0.5)
    original = (release / 'geometry.json').read_bytes()
    install_preview(release, tile)
    loaded = load_geometry(release)
    assert loaded['elevation_datum'] == geometry['elevation_datum']
    assert loaded['turbines'] == geometry['turbines']
    assert loaded['terrain_review']['alignment_status'] == 'provisional'
    assert 'provisional' in loaded['terrain']['source']
    assert len(loaded['terrain']['heights']) == 121
    assert (release / 'geometry.json').read_bytes() == original
    with pytest.raises(FileExistsError):
        install_preview(release, tile)


def test_preview_rejects_large_difference(tmp_path):
    """Do not install a preview if a foundation fails the screening limit."""
    release, tile, _ = setup_fixture(tmp_path, -1.5)
    with pytest.raises(ValueError, match='screening limit'):
        install_preview(release, tile)
    assert not (release / 'terrain_overlay.json').exists()
