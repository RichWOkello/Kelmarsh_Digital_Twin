"""Download immutable source files and verify the publisher's checksums."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
import shutil

ROOT = Path(__file__).resolve().parents[1]

def manifest():
    return json.loads((ROOT / 'config/source_manifest.json').read_text())

def digest(path, algorithm='md5'):
    checksum = hashlib.new(algorithm)
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(block)
    return checksum.hexdigest()

def verified(path, entry):
    return path.is_file() and digest(path) == entry['md5']

def acquire(entry, raw):
    raw = Path(raw)
    raw.mkdir(parents=True, exist_ok=True)
    target = raw / entry['name']
    if target.exists():
        if not verified(target, entry):
            raise ValueError(f'Checksum mismatch: {target}. Move the invalid file before retrying.')
        return target
    temporary = target.with_suffix(target.suffix + '.part')
    url = f"https://zenodo.org/records/{manifest()['record']}/files/{quote(entry['name'])}?download=1"
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Kelmarsh research project/1.0'}), timeout=120) as response, temporary.open('wb') as output:
            shutil.copyfileobj(response, output, length=1024*1024)
        if not verified(temporary, entry):
            raise ValueError(f'Download checksum mismatch: {target.name}')
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target
