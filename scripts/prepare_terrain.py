"""Locate terrain tile bounds, mosaic downloaded rasters and compare foundation heights."""
import argparse
import json
from pathlib import Path

import pandas as pd
import rasterio
from rasterio.merge import merge
from contextlib import ExitStack

from source.acquisition import ROOT, manifest, verified
from source.geometry import layout, terrain_from_raster


def reviewed_geometry():
    """Read the checksum-verified static file using the reviewed column definitions."""
    review = json.loads((ROOT / 'config/review.json').read_text(encoding='utf-8-sig'))
    schema = review['static_schema']
    path = ROOT / 'data/raw/Kelmarsh_WT_static.csv'
    entry = next(item for item in manifest()['files'] if item['name'] == path.name)
    if not verified(path, entry):
        raise ValueError('Static source checksum failed')
    if not schema.get('elevation_datum'):
        raise ValueError('Review the static vertical datum first')
    static = pd.read_csv(path, header=schema['header_row'])
    static.columns = static.columns.str.strip()
    return layout(static, schema)


def bounds(geometry):
    """Return the farm extent plus a two hundred and fifty metre margin plus a one-metre raster edge allowance."""
    east, north, _ = geometry['origin']
    points = geometry['turbines']
    return (min(east + p['x'] for p in points) - 251,
            min(north - p['z'] for p in points) - 251,
            max(east + p['x'] for p in points) + 251,
            max(north - p['z'] for p in points) + 251)


def mosaic(paths, output, geometry, datum):
    """Merge original ground elevation tiles and reject missing or inconsistent coverage."""
    if datum != geometry['elevation_datum']:
        raise ValueError('Terrain and static vertical datum must match')
    with ExitStack() as stack:
        sources = [stack.enter_context(rasterio.open(path)) for path in paths]
        for dataset in sources:
            if dataset.crs.to_epsg() != 27700 or any(abs(v - 1) > 1e-6 for v in dataset.res):
                raise ValueError('Expected British National Grid one-metre ground elevation tiles')
        data, transform = merge(sources, bounds=bounds(geometry), res=1, nodata=-9999, dtype='float32')
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix('.partial.tif')
    try:
        with rasterio.open(temporary, 'w', driver='GTiff', height=data.shape[1], width=data.shape[2], count=1, dtype='float32', crs='EPSG:27700', transform=transform, nodata=-9999) as destination:
            destination.write(data[:1])
        terrain_from_raster(geometry, temporary, 'Environment Agency one-metre composite ground elevation', datum)
        rows = []
        with rasterio.open(temporary) as dataset:
            for point in geometry['turbines']:
                east = geometry['origin'][0] + point['x']
                north = geometry['origin'][1] - point['z']
                elevation = float(next(dataset.sample([(east, north)]))[0])
                static = geometry['origin'][2] + point['elevation']
                rows.append({'turbine':point['turbine'], 'latitude':point['latitude'], 'longitude':point['longitude'], 'easting':east, 'northing':north, 'static_elevation':static, 'terrain_elevation':elevation, 'difference_metres':elevation-static, 'hub_height':point['hub_height']})
        output.with_suffix('.csv').write_text(pd.DataFrame(rows).to_csv(index=False))
        temporary.replace(output)
        print(pd.DataFrame(rows).to_string(index=False))
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiles', nargs='+', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'data/terrain/farm.tif')
    parser.add_argument('--datum')
    arguments = parser.parse_args()
    geometry = reviewed_geometry()
    print('British National Grid bounds (west, south, east, north):', bounds(geometry))
    print(pd.DataFrame(geometry['turbines']).to_string(index=False))
    if arguments.tiles:
        mosaic(arguments.tiles, arguments.output, geometry, arguments.datum)
