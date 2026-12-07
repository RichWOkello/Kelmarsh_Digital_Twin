from pathlib import Path
from fastapi.testclient import TestClient
import app as module

def test_empty_release_is_honest(tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'RELEASE', tmp_path)
    client = TestClient(module.app)
    assert client.get('/').status_code == 200
    assert client.get('/assets/main.js').status_code == 200
    assert client.get('/api/status').json()['ready'] is False
    assert client.get('/api/frame?time=2023-01-01T00:00:00Z').status_code == 503
    assert client.post('/api/upload', content='timestamp,turbine\n').status_code == 503

def test_reviewed_frame_endpoint_fixture(tmp_path, monkeypatch):
    import pandas as pd
    monkeypatch.setattr(module, 'RELEASE', tmp_path)
    module.month_data.cache_clear()
    (tmp_path / 'manifest.json').write_text('{"dataset":"fixture for endpoint test only"}')
    (tmp_path / 'months').mkdir()
    pd.DataFrame({
        'timestamp': ['2023-01-01T00:00:00Z'],
        'turbine': [1],
        'power': [123.0]}).to_csv(tmp_path / 'months/2023-01.csv.gz', index=False)
    c = TestClient(module.app)
    assert c.get('/api/frame', params={'time': '2023-01-01T00:00:00Z'}).json()['rows'][0]['power'] == 123
    assert c.get('/api/frame', params={'time': '2023-01-01T00:10:00Z'}).json()['rows'] == []
    assert c.get('/api/frame', params={'time': '2023-01-01T00:00:00'}).status_code == 400
    module.month_data.cache_clear()
