"""Check overlay acceptance with artificial software test elevations only."""
import hashlib
import json
import numpy as np
import pytest
from source.terrain_overlay import load_geometry
from fastapi.testclient import TestClient
import app


def fixture(release):
    """Construct a small software test release, not operational measurements."""
    points = [{'turbine': n, 'x': n * 10, 'z': n * 10} for n in range(1, 7)]
    base = {'turbines': points, 'terrain': None}
    raw = json.dumps(base).encode('utf-8')
    (release / 'geometry.json').write_bytes(raw)
    (release / 'manifest.json').write_text('{}', encoding='utf-8')
    grid = np.linspace(-100, 200, 121).tolist()
    overlay = {'base_geometry_sha256': hashlib.sha256(raw).hexdigest(),
               'vertical_datum': 'Ordnance Datum Newlyn',
               'static_datum_evidence': 'Artificial test fixture',
               'raster_provenance': 'Artificial test fixture',
               'terrain': {'x': grid, 'z': grid, 'heights': np.zeros((121, 121)).tolist()},
               'foundation_checks': [{'turbine': n, 'difference_metres': 0} for n in range(1, 7)]}
    return base, overlay, raw


def test_missing_overlay_preserves_ground(tmp_path):
    base, _, _ = fixture(tmp_path)
    assert load_geometry(tmp_path) == base


def test_matching_overlay_is_separate(tmp_path):
    base, overlay, raw = fixture(tmp_path)
    (tmp_path / 'terrain_overlay.json').write_text(json.dumps(overlay), encoding='utf-8')
    updated = load_geometry(tmp_path)
    assert updated['turbines'] == base['turbines']
    assert updated['terrain'] == overlay['terrain']
    assert (tmp_path / 'geometry.json').read_bytes() == raw


@pytest.mark.parametrize('defect', ['wrong_hash', 'bad_height', 'missing_evidence', 'bad_foundation'])
def test_invalid_overlay_is_rejected(tmp_path, monkeypatch, defect):
    _, overlay, _ = fixture(tmp_path)
    if defect == 'wrong_hash':
        overlay['base_geometry_sha256'] = 'wrong'
    elif defect == 'bad_height':
        overlay['terrain']['heights'][0][0] = None
    elif defect == 'missing_evidence':
        overlay['static_datum_evidence'] = ''
    else:
        overlay['foundation_checks'][0]['difference_metres'] = 6
    (tmp_path / 'terrain_overlay.json').write_text(json.dumps(overlay), encoding='utf-8')
    monkeypatch.setattr(app, 'RELEASE', tmp_path)
    assert TestClient(app.app).get('/api/geometry').status_code == 422
