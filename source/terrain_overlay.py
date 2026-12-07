"""Read an optional locally reviewed terrain overlay without modifying the trained release."""
import hashlib
import json
from pathlib import Path

import numpy as np


def load_geometry(release: Path):
    """Retain the original geometry unless a matching and valid overlay exists."""
    raw = (release / 'geometry.json').read_bytes()
    geometry = json.loads(raw)
    overlay_path = release / 'terrain_overlay.json'
    if not overlay_path.exists():
        return geometry
    overlay = json.loads(overlay_path.read_text(encoding='utf-8'))
    if overlay['base_geometry_sha256'] != hashlib.sha256(raw).hexdigest():
        raise ValueError('Terrain overlay belongs to a different release geometry')
    provisional = overlay.get('alignment_status') == 'provisional'
    if overlay['vertical_datum'] != 'Ordnance Datum Newlyn':
        raise ValueError('Terrain overlay has an unreviewed vertical datum')
    if not overlay.get('static_datum_evidence') or not overlay.get('raster_provenance'):
        raise ValueError('Terrain overlay lacks documented provenance')
    terrain = overlay['terrain']
    east = np.asarray(terrain['x'], dtype=float)
    south = np.asarray(terrain['z'], dtype=float)
    heights = np.asarray(terrain['heights'], dtype=float)
    # The original close-range mesh and the expanded measured tile are supported.
    valid_size = east.ndim == 1 and east.size in (121, 501)
    if (not valid_size or south.shape != east.shape
            or heights.shape != (east.size, east.size)
            or not np.isfinite(east).all() or not np.isfinite(south).all()
            or not np.isfinite(heights).all()
            or not (np.diff(east) > 0).all() or not (np.diff(south) > 0).all()):
        raise ValueError('Terrain overlay grid is incomplete or invalid')
    points = geometry['turbines']
    if (east[0] > min(p['x'] for p in points) or east[-1] < max(p['x'] for p in points)
            or south[0] > min(p['z'] for p in points) or south[-1] < max(p['z'] for p in points)):
        raise ValueError('Terrain overlay does not cover the six turbines')
    checks = overlay['foundation_checks']
    if sorted(c['turbine'] for c in checks) != list(range(1, 7)):
        raise ValueError('All six foundation elevations must be checked')
    tolerance = 1.0 if provisional else 5.0
    for check in checks:
        difference = float(check['difference_metres'])
        if not np.isfinite(difference) or abs(difference) > tolerance:
            raise ValueError('Terrain overlay foundation elevation check failed')
    geometry['terrain'] = terrain
    if provisional:
        # Keep the unknown publisher reference and explicitly label the visual alignment.
        terrain['source'] = (
            'Environment Agency measured terrain · provisional vertical alignment '
            '(publisher reference unconfirmed)'
        )
    else:
        geometry['elevation_datum'] = overlay['vertical_datum']
    geometry['terrain_review'] = {
        'static_datum_evidence': overlay['static_datum_evidence'],
        'raster_provenance': overlay['raster_provenance'],
        'foundation_checks': checks,
        'alignment_status': 'provisional' if provisional else 'confirmed',
        'raster_vertical_datum': overlay['vertical_datum'],
    }
    return geometry
