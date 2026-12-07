"""Install measured ground for exploratory display without asserting a common vertical reference."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio

from source.geometry import terrain_from_raster
from source.terrain_overlay import load_geometry


PROVENANCE = (
    'Environment Agency, 2022 one-metre composite digital terrain model, '
    'tile SP77NW, Ordnance Datum Newlyn; Open Government Licence version three. '
    'https://www.data.gov.uk/dataset/01b3ee39-da3f-47b6-83da-dc98e73a461f/'
    'lidar-composite-digital-terrain-model-dtm-1m'
)


def install_preview(release, raster_path):
    """Check the raster and publish a separately labelled terrain overlay."""
    original = (release / 'geometry.json').read_bytes()
    geometry = json.loads(original)
    east, north, base = geometry['origin']
    checks = []
    with rasterio.open(raster_path) as raster:
        if raster.crs is None or raster.crs.to_epsg() != 27700:
            raise ValueError('Expected British National Grid coordinates')
        if not np.allclose(raster.res, (1, 1), atol=1e-6):
            raise ValueError('Expected one-metre source raster')
        for point in geometry['turbines']:
            position = (east + point['x'], north - point['z'])
            if not (raster.bounds.left <= position[0] < raster.bounds.right
                    and raster.bounds.bottom < position[1] <= raster.bounds.top):
                raise ValueError('Turbine is outside the terrain raster')
            value = next(raster.sample([position], masked=True))[0]
            if (np.ma.is_masked(value) or not np.isfinite(value)
                    or (raster.nodata is not None and value == raster.nodata)):
                raise ValueError('Missing foundation elevation')
            published = base + point['elevation']
            difference = float(value) - published
            checks.append({
                'turbine': point['turbine'],
                'publisher_elevation': published,
                'raster_elevation': float(value),
                'difference_metres': difference,
            })
            print(f"Turbine {point['turbine']}: difference {difference:.3f} metres")
            if abs(difference) > 1.0:
                raise ValueError('Provisional one-metre foundation screening limit exceeded')
        # Check the entire requested mesh is inside the tile, not merely the turbines.
        points = geometry['turbines']
        west = east + min(p['x'] for p in points) - 250
        right = east + max(p['x'] for p in points) + 250
        south = north - max(p['z'] for p in points) - 250
        top = north - min(p['z'] for p in points) + 250
        if not (raster.bounds.left <= west and right < raster.bounds.right
                and raster.bounds.bottom < south and top <= raster.bounds.top):
            raise ValueError('Terrain raster does not cover the entire display mesh')

    # The mesh uses unshifted raster heights relative to the existing scene origin.
    # The temporary reference is explicitly provisional, not an attestation.
    provisional_reference = 'Provisional visual alignment; publisher reference unknown'
    geometry['elevation_datum'] = provisional_reference
    terrain_from_raster(geometry, raster_path, PROVENANCE, provisional_reference)
    record = {
        'base_geometry_sha256': hashlib.sha256(original).hexdigest(),
        'vertical_datum': 'Ordnance Datum Newlyn',
        'alignment_status': 'provisional',
        'static_datum_evidence': (
            'Publisher vertical reference is not documented. All six foundation '
            'differences must be within one metre for exploratory visual alignment. '
            'This screening rule is not proof of a common vertical reference.'
        ),
        'raster_provenance': PROVENANCE,
        'terrain': geometry['terrain'],
        'foundation_checks': checks,
        'tile_files': [raster_path.name],
    }
    # Validate in isolation before replacing any existing overlay.
    with TemporaryDirectory() as directory:
        staging = Path(directory)
        (staging / 'geometry.json').write_bytes(original)
        candidate = staging / 'terrain_overlay.json'
        candidate.write_text(json.dumps(record, allow_nan=False), encoding='utf-8')
        load_geometry(staging)
        output = release / 'terrain_overlay.json'
        if output.exists():
            raise FileExistsError('Existing overlay found; back it up before installing another')
        temporary = release / 'terrain_overlay.preview.partial.json'
        temporary.write_bytes(candidate.read_bytes())
        temporary.replace(output)
    print('Measured terrain overlay installed:', output)
    print('Provisional alignment only; publisher vertical reference remains unconfirmed.')


def main():
    """Read the local raster path and require explicit exploratory-use acknowledgement."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tile', required=True, type=Path)
    parser.add_argument('--release', type=Path, default=Path('public/release'))
    parser.add_argument('--accept-provisional-alignment', action='store_true')
    options = parser.parse_args()
    if not options.accept_provisional_alignment:
        parser.error('Explicit acceptance of provisional visual alignment is required')
    install_preview(options.release, options.tile)


if __name__ == '__main__':
    main()
