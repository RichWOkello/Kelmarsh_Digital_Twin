"""Attach reviewed ground elevations to an existing release without training models again."""
import argparse
import hashlib
import json
from pathlib import Path

import rasterio
from rasterio.merge import merge
from contextlib import ExitStack
import numpy as np

from source.acquisition import ROOT
from source.geometry import terrain_from_raster
from source.terrain_overlay import load_geometry

DATUM = 'Ordnance Datum Newlyn'
SOURCE = 'Environment Agency 2022 one-metre composite ground elevation; Open Government Licence version three'


def site_bounds(geometry):
    """Calculate the exact British National Grid rectangle around the farm."""
    east, north, _ = geometry['origin']
    points = geometry['turbines']
    return (
        east + min(p['x'] for p in points) - 251,
        north - max(p['z'] for p in points) - 251,
        east + max(p['x'] for p in points) + 251,
        north - min(p['z'] for p in points) + 251,
    )


def install(release, tiles, evidence, provenance):
    """Validate coverage, document elevation checks and publish a separate overlay."""
    if not evidence.strip() or not provenance.strip():
        raise ValueError('Static datum evidence and raster provenance are mandatory')
    raw = (release / 'geometry.json').read_bytes()
    geometry = json.loads(raw)
    # This is an explicit reviewer attestation, not a datum inferred from latitude.
    geometry['elevation_datum'] = DATUM
    output = release / 'terrain_overlay.json'
    temporary = release / 'terrain_overlay.partial.json'
    raster = release / 'terrain_overlay.partial.tif'
    try:
        with ExitStack() as stack:
            datasets = [stack.enter_context(rasterio.open(path)) for path in tiles]
            for dataset in datasets:
                if dataset.crs is None or dataset.crs.to_epsg() != 27700:
                    raise ValueError('Expected British National Grid raster')
                if not np.allclose(dataset.res, (1, 1), atol=1e-6):
                    raise ValueError('Expected original one-metre terrain tiles')
            data, transform = merge(datasets, bounds=site_bounds(geometry), res=1,
                                    nodata=-9999, dtype='float32')
        with rasterio.open(raster, 'w', driver='GTiff', height=data.shape[1],
                           width=data.shape[2], count=1, dtype='float32',
                           crs='EPSG:27700', transform=transform, nodata=-9999) as destination:
            destination.write(data[:1])
        terrain_from_raster(geometry, raster, SOURCE, DATUM)
        checks = []
        east, north, base = geometry['origin']
        with rasterio.open(raster) as dataset:
            for point in geometry['turbines']:
                measured = float(next(dataset.sample([(east + point['x'], north - point['z'])]))[0])
                static = base + point['elevation']
                checks.append({'turbine': point['turbine'], 'publisher_elevation': static,
                               'raster_elevation': measured, 'difference_metres': measured - static})
        record = {'base_geometry_sha256': hashlib.sha256(raw).hexdigest(),
                  'vertical_datum': DATUM, 'static_datum_evidence': evidence,
                  'raster_provenance': provenance, 'terrain': geometry['terrain'],
                  'foundation_checks': checks,
                  'tile_files': [str(path.name) for path in tiles]}
        temporary.write_text(json.dumps(record, allow_nan=False), encoding='utf-8')
        # The original geometry and every trained model remain untouched.
        temporary.replace(output)
        load_geometry(release)
        for check in checks:
            print(check)
        print('Terrain overlay installed:', output)
    finally:
        raster.unlink(missing_ok=True)
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, default=ROOT / 'public/release')
    parser.add_argument('--tiles', nargs='+', type=Path)
    parser.add_argument('--static-datum-evidence', type=Path)
    parser.add_argument('--raster-provenance', type=Path)
    parser.add_argument('--confirm-common-datum', action='store_true')
    arguments = parser.parse_args()
    geometry = json.loads((arguments.release / 'geometry.json').read_bytes())
    print('West, south, east, north in metres:', site_bounds(geometry))
    if not arguments.tiles:
        print('No terrain installed. Obtain the original tiles and confirm the common vertical datum.')
        return
    if not (arguments.confirm_common_datum and arguments.static_datum_evidence and arguments.raster_provenance):
        parser.error('Document both sources and explicitly confirm the common vertical datum')
    install(arguments.release, arguments.tiles,
            arguments.static_datum_evidence.read_text(encoding='utf-8-sig'),
            arguments.raster_provenance.read_text(encoding='utf-8-sig'))


if __name__ == '__main__':
    main()
