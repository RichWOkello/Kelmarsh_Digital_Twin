"""Verify that an aerial image cannot silently replace the measured ground."""
import json

import numpy as np
import pytest
import rasterio
from rasterio.enums import ColorInterp
from rasterio.transform import from_origin
from PIL import Image
from fastapi.testclient import TestClient

import app as application
from scripts.install_aerial_texture import install
from scripts.install_terrain_preview import install_preview
from source.aerial_texture import aerial_metadata
from source.terrain_overlay import load_geometry
from test_terrain_preview import setup_fixture


def make_image(path, width=800):
    """Write an artificial image with known north and south colours."""
    with rasterio.open(path, 'w', driver='GTiff', width=width, height=800,
                       count=3, dtype='uint8', crs='EPSG:27700',
                       transform=from_origin(471600, 278900, 1, 1)) as raster:
        pixels = np.zeros((3, 800, width), dtype=np.uint8)
        pixels[0, :400, :] = 230
        pixels[1, 400:, :] = 210
        raster.write(pixels)
        raster.colorinterp = (ColorInterp.red, ColorInterp.green, ColorInterp.blue)


def test_image_registration_and_north_up(tmp_path, monkeypatch):
    release, tile, _ = setup_fixture(tmp_path, -.5)
    install_preview(release, tile)
    original = (release / 'geometry.json').read_bytes()
    overlay = (release / 'terrain_overlay.json').read_bytes()
    image = tmp_path / 'artificial_image.tif'
    make_image(image)
    result = install(release, [image], 'Artificial test image', 'Test licence', 256)
    metadata = aerial_metadata(release, load_geometry(release))
    assert result == metadata
    picture = np.asarray(Image.open(release / f"aerial_{result['image_sha256']}.png"))
    assert picture[0, 128, 0] == 230
    assert picture[-1, 128, 1] == 210
    assert (release / 'geometry.json').read_bytes() == original
    assert (release / 'terrain_overlay.json').read_bytes() == overlay
    (release / 'manifest.json').write_text('{}', encoding='utf-8')
    monkeypatch.setattr(application, 'RELEASE', release)
    client = TestClient(application.app)
    assert client.get('/api/geometry').json()['aerial']['source'] == 'Artificial test image'
    assert client.get('/api/aerial-texture').headers['content-type'] == 'image/png'


def test_incomplete_image_does_not_replace_existing(tmp_path):
    release, tile, _ = setup_fixture(tmp_path, -.5)
    install_preview(release, tile)
    image = tmp_path / 'artificial_image.tif'
    make_image(image)
    install(release, [image], 'Artificial test image', 'Test licence', 256)
    manifest = (release / 'aerial_texture.json').read_bytes()
    small = tmp_path / 'incomplete.tif'
    make_image(small, width=100)
    with pytest.raises(ValueError, match='full terrain coverage'):
        install(release, [small], 'Artificial incomplete image', 'Test licence', 256)
    assert (release / 'aerial_texture.json').read_bytes() == manifest


def test_image_rejected_after_terrain_change(tmp_path):
    release, tile, _ = setup_fixture(tmp_path, -.5)
    install_preview(release, tile)
    image = tmp_path / 'artificial_image.tif'
    make_image(image)
    install(release, [image], 'Artificial test image', 'Test licence', 256)
    with (release / 'terrain_overlay.json').open('a', encoding='utf-8') as stream:
        stream.write('\n')
    with pytest.raises(ValueError, match='different terrain'):
        aerial_metadata(release, load_geometry(release))


def test_height_raster_is_not_an_aerial_image(tmp_path):
    release, tile, _ = setup_fixture(tmp_path, -.5)
    install_preview(release, tile)
    with pytest.raises(ValueError, match='natural-colour'):
        install(release, [tile], 'Artificial height file', 'Test licence', 256)
