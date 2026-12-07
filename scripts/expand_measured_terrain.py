"""Expand the display terrain from the already downloaded measured tile."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio

from source.terrain_overlay import load_geometry


def triangle_height(xs, zs, heights, x, z):
    """Interpolate exactly as the browser triangulates the measured display mesh."""
    i = int(np.clip(np.searchsorted(xs, x, side='right') - 1, 0, len(xs) - 2))
    j = int(np.clip(np.searchsorted(zs, z, side='right') - 1, 0, len(zs) - 2))
    u = (x - xs[i]) / (xs[i + 1] - xs[i])
    v = (z - zs[j]) / (zs[j + 1] - zs[j])
    if u + v <= 1:
        corner = heights[j, i]
        return corner + u * (heights[j, i + 1] - corner) + v * (heights[j + 1, i] - corner)
    corner = heights[j + 1, i + 1]
    return corner + (1 - u) * (heights[j + 1, i] - corner) + (1 - v) * (heights[j, i + 1] - corner)


def expand_terrain(release, tile):
    """Validate the original overlay, sample the full tile and preserve the old mesh."""
    release = Path(release)
    tile = Path(tile)
    original = release / 'terrain_overlay.json'
    if not original.is_file():
        raise FileNotFoundError('Install the reviewed provisional terrain overlay first')
    geometry = load_geometry(release)
    record = json.loads(original.read_text(encoding='utf-8'))
    if record.get('alignment_status') != 'provisional':
        raise ValueError('This expansion is intended for the reviewed provisional alignment')
    east, north, base = geometry['origin']
    previous = record['terrain']
    # Read the measured raster directly; never extrapolate missing cells.
    with rasterio.open(tile) as raster:
        if raster.crs is None or raster.crs.to_epsg() != 27700:
            raise ValueError('Expected British National Grid coordinates')
        if not np.allclose(raster.res, (1, 1), atol=1e-6):
            raise ValueError('Expected one-metre source cells')
        if raster.transform.b != 0 or raster.transform.d != 0 or raster.transform.a <= 0 or raster.transform.e >= 0:
            raise ValueError('Expected an unrotated north-up elevation raster')
        west, south, right, top = raster.bounds
        if not (west <= east + previous['x'][0] and east + previous['x'][-1] <= right
                and south <= north - previous['z'][-1] and north - previous['z'][0] <= top):
            raise ValueError('Tile must cover the previous measured display mesh')
        x_coordinates = np.linspace(west + .5, right - .5, 501)
        north_coordinates = np.linspace(top - .5, south + .5, 501)
        columns = np.floor(x_coordinates - west).astype(int)
        rows = np.floor(top - north_coordinates).astype(int)
        measured = raster.read(1, masked=True)[np.ix_(rows, columns)]
        if np.ma.getmaskarray(measured).any() or not np.isfinite(measured).all():
            raise ValueError('Expanded measured grid contains missing elevations; old overlay retained')
        xs = x_coordinates - east
        zs = north - north_coordinates
        heights = np.asarray(measured, dtype=float) - base
        checks = []
        for point in geometry['turbines']:
            position = (east + point['x'], north - point['z'])
            value = next(raster.sample([position], masked=True))[0]
            if np.ma.is_masked(value) or not np.isfinite(value):
                raise ValueError('Missing foundation measurement')
            published = base + point['elevation']
            difference = float(value) - published
            mesh_difference = triangle_height(xs, zs, heights, point['x'], point['z']) - point['elevation']
            if abs(difference) > 1 or abs(mesh_difference) > 2:
                raise ValueError('Expanded foundation screening failed; old overlay retained')
            checks.append({'turbine': point['turbine'], 'publisher_elevation': published,
                           'raster_elevation': float(value), 'difference_metres': difference,
                           'display_mesh_difference_metres': float(mesh_difference)})
            print(f"Turbine {point['turbine']}: raster difference {difference:.3f} metres; display mesh {mesh_difference:.3f} metres")
    record['terrain'] = {
        'x': xs.tolist(), 'z': zs.tolist(), 'heights': heights.tolist(),
        'source': record['raster_provenance'],
        'sampling': '501 by 501 nearest measured cells across the full tile',
    }
    record['foundation_checks'] = checks
    record['tile_files'] = [tile.name]
    with tile.open('rb') as file:
        record['local_raster_sha256'] = hashlib.file_digest(file, 'sha256').hexdigest()
    # Validate a candidate before replacing the active overlay. Keep a reversible backup.
    with TemporaryDirectory() as folder:
        staging = Path(folder)
        (staging / 'geometry.json').write_bytes((release / 'geometry.json').read_bytes())
        candidate = staging / 'terrain_overlay.json'
        candidate.write_text(json.dumps(record, allow_nan=False, separators=(',', ':')), encoding='utf-8')
        load_geometry(staging)
        backup = release / 'terrain_overlay.before_studio.json'
        if not backup.exists():
            backup.write_bytes(original.read_bytes())
        temporary = release / 'terrain_overlay.studio.partial.json'
        temporary.write_bytes(candidate.read_bytes())
        temporary.replace(original)
    print('Expanded measured terrain installed:', original)
    print('Grid: 501 by 501 samples. The publisher vertical reference remains unconfirmed.')
    print('Existing terrain backup:', backup)


def main():
    """Require explicit acceptance of the provisional vertical alignment."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tile', type=Path, required=True)
    parser.add_argument('--release', type=Path, default=Path('public/release'))
    parser.add_argument('--accept-provisional-alignment', action='store_true')
    options = parser.parse_args()
    if not options.accept_provisional_alignment:
        parser.error('Explicit acceptance of provisional vertical alignment is required')
    expand_terrain(options.release, options.tile)


if __name__ == '__main__':
    main()
