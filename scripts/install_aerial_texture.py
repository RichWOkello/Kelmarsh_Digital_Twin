"""Align licensed, natural-colour aerial imagery to the existing measured ground."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import ColorInterp, Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject

from source.aerial_texture import digest
from source.terrain_overlay import load_geometry


def install(release, tiles, source, licence, size=4096):
    """Mosaic natural-colour images; reject unreferenced or incomplete coverage."""
    release = Path(release)
    geometry = load_geometry(release)
    terrain = geometry.get('terrain')
    if not terrain or not (release / 'terrain_overlay.json').exists():
        raise ValueError('Install measured terrain before aerial imagery')
    if not source.strip() or not licence.strip() or not 256 <= size <= 4096:
        raise ValueError('Provide source, licence and an image size between 256 and 4096')
    east, north, _ = geometry['origin']
    bounds = [terrain['x'][0], terrain['z'][0], terrain['x'][-1], terrain['z'][-1]]
    west, top, right, bottom = east + bounds[0], north - bounds[1], east + bounds[2], north - bounds[3]
    transform = from_bounds(west, bottom, right, top, size, size)
    mosaic = np.zeros((3, size, size), dtype=np.uint8)
    covered = np.zeros((size, size), dtype=bool)
    provenance = []
    for path in map(Path, tiles):
        with rasterio.open(path) as raster:
            if raster.crs is None:
                raise ValueError(f'No coordinate reference system: {path.name}')
            colours = list(raster.colorinterp)
            required = [ColorInterp.red, ColorInterp.green, ColorInterp.blue]
            if not all(colour in colours for colour in required):
                raise ValueError(f'Expected explicitly identified natural-colour bands: {path.name}')
            bands = [colours.index(colour) + 1 for colour in required]
            if any(raster.dtypes[band - 1] != 'uint8' for band in bands):
                raise ValueError('Use eight-bit natural-colour imagery, not unscaled reflectance')
            valid = np.zeros((size, size), dtype=np.uint8)
            reproject(raster.dataset_mask(), valid, src_transform=raster.transform,
                      src_crs=raster.crs, dst_transform=transform, dst_crs='EPSG:27700',
                      resampling=Resampling.nearest)
            pixels = valid > 0
            for index, band in enumerate(bands):
                data = np.zeros_like(valid)
                reproject(rasterio.band(raster, band), data, dst_transform=transform,
                          dst_crs='EPSG:27700', resampling=Resampling.bilinear)
                mosaic[index, pixels] = data[pixels]
            covered |= pixels
        provenance.append({'file': path.name, 'sha256': digest(path)})
    if not covered.all():
        raise ValueError(f'Image coverage is {covered.mean():.2%}; full terrain coverage required. Existing image retained.')
    # A fingerprinted image is published first; the manifest switches only after success.
    with TemporaryDirectory(dir=release) as directory:
        image = Path(directory) / 'image.png'
        Image.fromarray(np.moveaxis(mosaic, 0, -1)).save(image, compress_level=4)
        checksum = digest(image)
        destination = release / f'aerial_{checksum}.png'
        image.replace(destination)
        record = {'source': source, 'licence': licence, 'bounds': bounds, 'width': size,
                  'height': size, 'image_sha256': checksum, 'source_files': provenance,
                  'geometry_sha256': digest(release / 'geometry.json'),
                  'terrain_sha256': digest(release / 'terrain_overlay.json')}
        manifest = Path(directory) / 'manifest.json'
        manifest.write_text(json.dumps(record, indent=2), encoding='utf-8')
        manifest.replace(release / 'aerial_texture.json')
    return record


def main():
    """Accept only local imagery with a documented source and redistribution licence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tile', nargs='+', required=True, type=Path)
    parser.add_argument('--source', required=True)
    parser.add_argument('--licence', required=True)
    parser.add_argument('--size', type=int, default=4096)
    parser.add_argument('--release', type=Path, default=Path('public/release'))
    arguments = parser.parse_args()
    result = install(arguments.release, arguments.tile, arguments.source, arguments.licence, arguments.size)
    print('Aerial texture installed:', result['width'], 'by', result['height'])
    print('Terrain and trained models are unchanged.')


if __name__ == '__main__':
    main()
