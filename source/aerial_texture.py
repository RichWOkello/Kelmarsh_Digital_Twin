"""Validate the optional, georeferenced landscape photograph."""
import hashlib
import json
from pathlib import Path


def digest(path):
    """Calculate a file fingerprint without loading the entire file at once."""
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def aerial_metadata(release, geometry):
    """Reject a photograph that no longer matches the reviewed terrain."""
    release = Path(release)
    manifest = release / 'aerial_texture.json'
    if not manifest.exists():
        return None
    record = json.loads(manifest.read_text(encoding='utf-8'))
    terrain = geometry.get('terrain')
    if not terrain:
        raise ValueError('Aerial imagery requires measured terrain')
    bounds = [terrain['x'][0], terrain['z'][0], terrain['x'][-1], terrain['z'][-1]]
    if (record['bounds'] != bounds or record['geometry_sha256'] != digest(release / 'geometry.json')
            or record['terrain_sha256'] != digest(release / 'terrain_overlay.json')):
        raise ValueError('Aerial imagery belongs to different terrain; reinstall the image')
    image = release / ('aerial_' + record['image_sha256'] + '.png')
    if not image.is_file() or digest(image) != record['image_sha256']:
        raise ValueError('Aerial texture is missing or failed its fingerprint check')
    return record
