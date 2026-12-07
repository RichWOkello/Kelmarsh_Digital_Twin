"""Fetch one licensed Sentinel-2 map image for the exact reviewed terrain bounds."""
import argparse
import math
import time
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

import numpy as np
from PIL import Image
import rasterio
from rasterio.enums import ColorInterp
from rasterio.transform import from_bounds
from rasterio.warp import transform_bounds

from scripts.install_aerial_texture import install
from source.terrain_overlay import load_geometry

ENDPOINT = 'https://tiles.maps.eox.at/map'
TILE_ENDPOINT = 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g'
MERCATOR_LIMIT = 20037508.342789244
SOURCE = ('EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH '
          '(Contains modified Copernicus Sentinel data 2016)')
LICENCE = 'CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)'


def image_request(geometry):
    """Return a north-up Web Mercator envelope with a small edge buffer."""
    t = geometry.get('terrain')
    if not t:
        raise ValueError('Install the reviewed measured terrain first.')
    e, n, _ = geometry['origin']
    bounds = (e + t['x'][0], n - t['z'][-1], e + t['x'][-1], n - t['z'][0])
    west, south, east, north = transform_bounds('EPSG:27700', 'EPSG:3857', *bounds, densify_pts=21)
    bbox = (west - 80, south - 80, east + 80, north + 80)
    dx, dy = bbox[2] - bbox[0], bbox[3] - bbox[1]
    width, height = max(256, round(1024 * dx / max(dx, dy))), max(256, round(1024 * dy / max(dx, dy)))
    params = dict(SERVICE='WMS', VERSION='1.1.1', REQUEST='GetMap', LAYERS='s2cloudless_3857',
                  STYLES='', SRS='EPSG:3857', BBOX=','.join(f'{v:.6f}' for v in bbox),
                  WIDTH=width, HEIGHT=height, FORMAT='image/png', TRANSPARENT='TRUE')
    # Use exactly the coordinates sent to the service in the output transform.
    bbox = tuple(map(float, params['BBOX'].split(',')))
    return ENDPOINT + '?' + urlencode(params), bbox, width, height


def fetch(url):
    """Read a bounded image response; report useful server errors."""
    request = Request(url, headers={'User-Agent': 'KelmarshDigitalTwin/1.0 (regional map request)',
                                    'Accept': 'image/png,image/jpeg'})
    try:
        with urlopen(request, timeout=60) as response:
            content_type = response.headers.get_content_type()
            payload = response.read(12 * 1024 * 1024 + 1)
    except HTTPError as error:
        detail = ' '.join(error.read(400).decode('utf-8', errors='replace').split())
        raise ValueError(f'HTTP {error.code}: {detail}') from error
    if len(payload) > 12 * 1024 * 1024:
        raise ValueError('Map response exceeds the expected size.')
    if not (payload.startswith(b'\x89PNG\r\n\x1a\n') or payload.startswith(b'\xff\xd8\xff')):
        detail = ' '.join(payload[:400].decode('utf-8', errors='replace').split())
        raise ValueError(f'Map server returned {content_type}, not an image: {detail}')
    return payload


def tile_grid(bbox, zoom=14):
    """Return inclusive XYZ bounds and matching Web Mercator image bounds."""
    west, south, east, north = bbox
    span = 2 * MERCATOR_LIMIT / (2 ** zoom)
    x0 = math.floor((west + MERCATOR_LIMIT) / span)
    x1 = math.floor((east + MERCATOR_LIMIT) / span)
    y0 = math.floor((MERCATOR_LIMIT - north) / span)
    y1 = math.floor((MERCATOR_LIMIT - south) / span)
    if not (0 <= x0 <= x1 < 2 ** zoom and 0 <= y0 <= y1 < 2 ** zoom):
        raise ValueError('Requested area outside the supported tile grid.')
    if (x1-x0+1)*(y1-y0+1) > 36:
        raise ValueError('Tile request exceeds the small-area download limit.')
    bounds = (x0*span-MERCATOR_LIMIT, MERCATOR_LIMIT-(y1+1)*span,
              (x1+1)*span-MERCATOR_LIMIT, MERCATOR_LIMIT-y0*span)
    return x0, y0, x1, y1, bounds


def fetch_tiles(bbox, download=fetch, delay=0.4):
    """Download a bounded set of 2016 tiles sequentially; preserve north-up placement."""
    zoom = 14
    x0, y0, x1, y1, bounds = tile_grid(bbox, zoom)
    width, height = (x1-x0+1)*256, (y1-y0+1)*256
    mosaic = Image.new('RGB', (width, height))
    total = (x1-x0+1)*(y1-y0+1)
    count = 0
    for y in range(y0, y1+1):
        for x in range(x0, x1+1):
            url = f'{TILE_ENDPOINT}/{zoom}/{y}/{x}.jpg'
            count += 1
            print(f'Satellite tile {count}/{total}', flush=True)
            with Image.open(BytesIO(download(url))) as image:
                if image.format not in ('JPEG', 'PNG') or image.size != (256, 256):
                    raise ValueError(f'Invalid satellite tile {zoom}/{y}/{x}.')
                rgba = np.asarray(image.convert('RGBA'))
                if not (rgba[:,:,3] == 255).all() or np.max(rgba[:,:,:3].std(axis=(0,1))) < 2:
                    raise ValueError(f'Blank or incomplete satellite tile {zoom}/{y}/{x}.')
                mosaic.paste(image.convert('RGB'), ((x-x0)*256, (y-y0)*256))
            if count < total and delay:
                time.sleep(delay)
    stream = BytesIO()
    mosaic.save(stream, format='PNG')
    return stream.getvalue(), bounds, width, height


def write_geotiff(payload, path, bbox, width, height):
    """Reject blank/service-error imagery; retain any source transparency as a mask."""
    with Image.open(BytesIO(payload)) as picture:
        if picture.format not in ('PNG', 'JPEG') or picture.size != (width, height):
            raise ValueError('Map response dimensions or format do not match the request.')
        pixels = np.asarray(picture.convert('RGBA'))
    visible = pixels[:, :, 3] == 255
    if not visible.any() or np.max(pixels[:, :, :3][visible].std(axis=0)) < 2:
        raise ValueError('The map response is blank or has no visible landscape variation.')
    with rasterio.open(path, 'w', driver='GTiff', width=width, height=height,
                       count=3, dtype='uint8', crs='EPSG:3857',
                       transform=from_bounds(*bbox, width, height), compress='deflate') as output:
        output.write(np.moveaxis(pixels[:, :, :3], -1, 0))
        output.colorinterp = (ColorInterp.red, ColorInterp.green, ColorInterp.blue)
        output.write_mask(visible.astype('uint8') * 255)


def install_mosaic(release, download=fetch, *, fallback=None, tiles_only=False):
    """Use existing alignment checks and atomic manifest publication."""
    release = Path(release)
    geometry = load_geometry(release)
    url, bbox, width, height = image_request(geometry)
    print('Requesting 2016 Sentinel-2 cloudless imagery for the measured terrain...')
    with TemporaryDirectory() as folder:
        tile = Path(folder) / 'EOxCloudless_2016_EPSG3857.tif'
        if tiles_only:
            payload, tile_bounds, tile_width, tile_height = (fallback or fetch_tiles)(bbox)
            write_geotiff(payload, tile, tile_bounds, tile_width, tile_height)
        else:
            try:
                write_geotiff(download(url), tile, bbox, width, height)
            except (ValueError, OSError, URLError) as error:
                if fallback is None:
                    raise
                print(f'Map-image request failed: {error}', flush=True)
                print('Trying the separate 2016 satellite tile service...', flush=True)
                payload, tile_bounds, tile_width, tile_height = fallback(bbox)
                write_geotiff(payload, tile, tile_bounds, tile_width, tile_height)
        result = install(release, [tile], SOURCE, LICENCE, size=1024)
    print('Satellite texture installed. Source:', SOURCE)
    print('Image:', f"aerial_{result['image_sha256']}.png")
    print('Measured terrain, turbine coordinates and trained models unchanged.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, default=Path('public/release'))
    parser.add_argument('--tiles-only', action='store_true', help='Skip the WMS request and use the WMTS tile service.')
    args = parser.parse_args()
    try:
        install_mosaic(args.release, fallback=fetch_tiles, tiles_only=args.tiles_only)
    except Exception as error:
        parser.exit(1, f'Installation failed: {error}\nExisting terrain/imagery remains in use if publication did not succeed.\n')


if __name__ == '__main__':
    main()
