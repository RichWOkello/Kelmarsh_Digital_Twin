"""Check the expanded measured terrain with artificial software fixtures."""
import json

import numpy as np
import pytest
import rasterio

from scripts.expand_measured_terrain import expand_terrain, triangle_height
from scripts.install_terrain_preview import install_preview
from source.terrain_overlay import load_geometry
from test_terrain_preview import setup_fixture


def test_triangle_interpolation():
    """Use the same diagonal and triangles as the browser mesh."""
    coordinates = np.array([0, 1])
    heights = np.array([[0, 4], [8, 16]])
    assert triangle_height(coordinates, coordinates, heights, .25, .25) == 3
    assert triangle_height(coordinates, coordinates, heights, .75, .75) == 11


def test_expanded_grid_preserves_positions_and_backup(tmp_path):
    """Expand only the overlay and retain its previous version."""
    release, tile, base = setup_fixture(tmp_path, -.5)
    install_preview(release, tile)
    geometry_bytes = (release / 'geometry.json').read_bytes()
    old = (release / 'terrain_overlay.json').read_bytes()
    expand_terrain(release, tile)
    result = load_geometry(release)
    assert result['turbines'] == base['turbines']
    assert len(result['terrain']['x']) == 501
    assert result['terrain_review']['alignment_status'] == 'provisional'
    assert (release / 'geometry.json').read_bytes() == geometry_bytes
    assert (release / 'terrain_overlay.before_studio.json').read_bytes() == old
    assert json.loads((release / 'terrain_overlay.json').read_text())['foundation_checks'][0]['difference_metres'] == -.5


def test_missing_expanded_cell_preserves_previous_overlay(tmp_path):
    """Do not fabricate missing terrain outside the original display crop."""
    release, tile, _ = setup_fixture(tmp_path, -.5)
    install_preview(release, tile)
    old = (release / 'terrain_overlay.json').read_bytes()
    with rasterio.open(tile, 'r+') as raster:
        values = raster.read(1)
        values[0, 0] = raster.nodata
        raster.write(values, 1)
    with pytest.raises(ValueError, match='missing elevations'):
        expand_terrain(release, tile)
    assert (release / 'terrain_overlay.json').read_bytes() == old
