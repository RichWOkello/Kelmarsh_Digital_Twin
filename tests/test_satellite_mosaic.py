from io import BytesIO
from urllib.parse import parse_qs, urlsplit
import numpy as np
import pytest
import rasterio
from PIL import Image
from rasterio.warp import transform_bounds
from scripts.install_satellite_mosaic import image_request, write_geotiff


def test_request_contains_reviewed_rectangle():
    geometry = {'origin': [472500, 277500, 150], 'terrain': {'x': [-2500, 2500], 'z': [-2500, 2500]}}
    url, bbox, width, height = image_request(geometry)
    expected = transform_bounds('EPSG:27700', 'EPSG:3857', 470000, 275000, 475000, 280000)
    assert bbox[0] < expected[0] and bbox[1] < expected[1]
    assert bbox[2] > expected[2] and bbox[3] > expected[3]
    query = parse_qs(urlsplit(url).query)
    assert query['LAYERS'] == ['s2cloudless_3857']
    assert query['WIDTH'] == [str(width)] and query['HEIGHT'] == [str(height)]


def payload(pixels):
    stream = BytesIO()
    Image.fromarray(pixels).save(stream, format='PNG')
    return stream.getvalue()


def test_geotiff_orientation_and_transparency(tmp_path):
    pixels = np.zeros((8, 8, 4), dtype=np.uint8)
    pixels[:, :, 3] = 255
    pixels[:4, :, 0] = 200
    pixels[4:, :, 1] = 200
    pixels[0, 0, 3] = 0
    path = tmp_path / 'test.tif'
    write_geotiff(payload(pixels), path, (0, 0, 80, 80), 8, 8)
    with rasterio.open(path) as raster:
        assert raster.crs.to_epsg() == 3857
        assert raster.transform.e == -10
        assert raster.read(1)[1, 0] == 200
        assert raster.read(2)[7, 0] == 200
        assert raster.dataset_mask()[0, 0] == 0


def test_reject_blank_and_wrong_size(tmp_path):
    pixels = np.full((8, 8, 3), 100, dtype=np.uint8)
    with pytest.raises(ValueError, match='blank'):
        write_geotiff(payload(pixels), tmp_path / 'blank.tif', (0, 0, 80, 80), 8, 8)
    with pytest.raises(ValueError, match='dimensions'):
        write_geotiff(payload(pixels), tmp_path / 'blank.tif', (0, 0, 80, 80), 9, 8)


def test_full_install_with_simulated_response(tmp_path):
    import hashlib
    import json
    from scripts.install_satellite_mosaic import install_mosaic
    from source.aerial_texture import aerial_metadata
    from source.terrain_overlay import load_geometry
    release = tmp_path / 'release'
    release.mkdir()
    geometry = {'origin': [472500, 277500, 150], 'turbines': [
        {'turbine': i, 'x': i * 50, 'z': i * 50} for i in range(1, 7)]}
    original = json.dumps(geometry).encode()
    (release / 'geometry.json').write_bytes(original)
    coords = np.linspace(-2500, 2500, 121).tolist()
    overlay = {'base_geometry_sha256': hashlib.sha256(original).hexdigest(),
               'alignment_status': 'provisional', 'vertical_datum': 'Ordnance Datum Newlyn',
               'static_datum_evidence': 'Synthetic test only', 'raster_provenance': ['Synthetic'],
               'terrain': {'x': coords, 'z': coords, 'heights': np.zeros((121, 121)).tolist()},
               'foundation_checks': [{'turbine': i, 'difference_metres': 0} for i in range(1, 7)]}
    terrain_bytes = json.dumps(overlay).encode()
    (release / 'terrain_overlay.json').write_bytes(terrain_bytes)
    def simulated_download(url):
        params = parse_qs(urlsplit(url).query)
        w, h = int(params['WIDTH'][0]), int(params['HEIGHT'][0])
        pixels = np.zeros((h, w, 3), dtype=np.uint8)
        pixels[:h//2, :, 0] = 180
        pixels[h//2:, :, 1] = 190
        return payload(pixels)
    result = install_mosaic(release, simulated_download)
    assert result == aerial_metadata(release, load_geometry(release))
    assert (release / 'geometry.json').read_bytes() == original
    assert (release / 'terrain_overlay.json').read_bytes() == terrain_bytes
    installed = (release / 'aerial_texture.json').read_bytes()
    with pytest.raises(ValueError):
        install_mosaic(release, lambda _: payload(np.zeros((8,8,3), dtype=np.uint8)))
    assert (release / 'aerial_texture.json').read_bytes() == installed
    def rejected(_):
        raise ValueError('simulated WMS failure')
    def alternative(bbox):
        a = np.zeros((64,64,3), dtype=np.uint8)
        a[:32,:,0] = 200; a[32:,:,1] = 200
        return payload(a), bbox, 64, 64
    result = install_mosaic(release, rejected, fallback=alternative)
    assert result == aerial_metadata(release, load_geometry(release))
    assert (release / 'geometry.json').read_bytes() == original
    assert (release / 'terrain_overlay.json').read_bytes() == terrain_bytes


def test_tile_grid_covers_target_bounds_and_is_north_up():
    from scripts.install_satellite_mosaic import tile_grid, MERCATOR_LIMIT
    geometry = {'origin': [472500, 277500, 150], 'terrain': {'x': [-2500, 2500], 'z': [-2500, 2500]}}
    _, bbox, _, _ = image_request(geometry)
    x0,y0,x1,y1,bounds = tile_grid(bbox)
    assert bounds[0] <= bbox[0] and bounds[1] <= bbox[1]
    assert bounds[2] >= bbox[2] and bounds[3] >= bbox[3]
    assert (x1-x0+1)*(y1-y0+1) <= 36
    assert bounds[3] == MERCATOR_LIMIT - y0 * (2 * MERCATOR_LIMIT / 2**14)


def test_tiles_are_mosaicked_in_correct_order():
    from scripts.install_satellite_mosaic import fetch_tiles, tile_grid, MERCATOR_LIMIT
    span = 2*MERCATOR_LIMIT/2**14
    bbox = (-span*.5, -span*.5, span*.5, span*.5)
    x0,y0,x1,y1,_ = tile_grid(bbox)
    def fake(url):
        _, y, x = url.split('/')[-3:]
        x = int(x.split('.')[0]); y = int(y)
        arr = np.zeros((256,256,3), dtype=np.uint8)
        arr[:,:,0] = 40 + 100*(x-x0)
        arr[:,:,1] = 40 + 100*(y-y0)
        arr[:,:,2] = np.arange(256,dtype=np.uint8)[None,:]
        stream = BytesIO(); Image.fromarray(arr).save(stream, format='JPEG'); return stream.getvalue()
    data, bounds, w,h = fetch_tiles(bbox, fake, delay=0)
    assert (w,h) == (512,512)
    a = np.asarray(Image.open(BytesIO(data)))
    assert a[128,128,0] < a[128,384,0]
    assert a[128,128,1] < a[384,128,1]
    assert bounds[1] < 0 < bounds[3]
    with pytest.raises(ValueError, match='Blank'):
        fetch_tiles(bbox, lambda _: payload(np.zeros((256,256,3),dtype=np.uint8)), delay=0)


def test_jpeg_response_is_supported(tmp_path):
    arr = np.zeros((32,32,3),dtype=np.uint8)
    arr[:16,:,0] = 200
    arr[16:,:,1] = 200
    stream=BytesIO(); Image.fromarray(arr).save(stream,format='JPEG')
    path=tmp_path/'test.tif'
    write_geotiff(stream.getvalue(),path,(0,0,320,320),32,32)
    with rasterio.open(path) as raster:
        assert raster.read(1)[4,4]>180 and raster.read(2)[28,4]>180
