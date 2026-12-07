"""Export the existing reviewed serving release, not raw data or training assets."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import re
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ('manifest.json', 'geometry.json', 'models.joblib', 'events.csv.gz',
            'evaluation.csv', 'model_metrics.csv', 'failures.csv', 'thresholds.json')
OPTIONAL = ('terrain_overlay.json', 'omitted_targets.csv', 'feature_disposition.csv')
PACKAGES = ('numpy', 'pandas', 'scikit-learn', 'joblib', 'scipy', 'threadpoolctl',
            'fastapi', 'starlette', 'pydantic', 'uvicorn')


def select_files(release):
    release = release.resolve()
    def checked(name):
        path = release / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(release):
            raise ValueError(f'Missing or unsafe serving file: {name}')
        return path
    files = [checked(name) for name in REQUIRED]
    manifest = json.loads(files[0].read_text(encoding='utf-8-sig'))
    if manifest.get('sequence_enabled'):
        raise ValueError('Sequence-enabled releases require a separate compatible PyTorch serving image.')
    months = manifest.get('months')
    if not isinstance(months, list) or not months or len(set(months)) != len(months):
        raise ValueError('Invalid month list in release manifest')
    for month in months:
        if not isinstance(month, str) or not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])', month):
            raise ValueError('Invalid month in release manifest')
        files.append(checked(f'months/{month}.csv.gz'))
    files += [checked(name) for name in OPTIONAL if (release / name).exists()]
    aerial = release / 'aerial_texture.json'
    if aerial.exists():
        record = json.loads(checked(aerial.name).read_text(encoding='utf-8-sig'))
        sha = record.get('image_sha256', '')
        if not re.fullmatch(r'[0-9a-f]{64}', sha):
            raise ValueError('Invalid aerial image fingerprint')
        image = checked(f'aerial_{sha}.png')
        with image.open('rb') as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1024*1024), b''):
                digest.update(block)
            if digest.hexdigest() != sha:
                raise ValueError('Aerial image checksum mismatch')
        files.extend([aerial, image])
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--export', action='store_true', help='Create archive after reviewing data rights and contents')
    p.add_argument('--output', type=Path, default=ROOT.parent/'Kelmarsh_Public_Release.tar.gz')
    a = p.parse_args()
    release = ROOT/'public/release'
    files = select_files(release)
    print(f'{len(files)} files; {sum(f.stat().st_size for f in files)/1024**3:.2f} GiB serving data')
    print('Python:', sys.version.split()[0])
    print('Archive excludes review.json, audit_status.json, raw data, private configuration and training folders.')
    print('Review the release manifest, event descriptions, feature disposition and imagery attribution before publication.')
    for f in files:
        print(f.relative_to(release))
    if not a.export:
        print('Inspection only. Run with --export after completing the public data review.')
        return
    if a.output.exists():
        raise FileExistsError(f'Choose a new output path; not overwriting {a.output}')
    lock = '\n'.join(f'{name}=={metadata.version(name)}' for name in PACKAGES)+'\n'
    deploy = ROOT/'deploy'
    deploy.mkdir(exist_ok=True)
    (deploy/'serving-lock.txt').write_text(lock, encoding='ascii')
    (deploy/'runtime.env').write_text(f'PYTHON_VERSION={sys.version_info.major}.{sys.version_info.minor}\n', encoding='ascii')
    try:
        with tarfile.open(a.output, 'x:gz', compresslevel=1) as archive:
            for f in files:
                archive.add(f, arcname='public/release/'+f.relative_to(release).as_posix(), recursive=False)
            for name in ('serving-lock.txt','runtime.env'):
                archive.add(deploy/name, arcname='deploy/'+name, recursive=False)
    except Exception:
        a.output.unlink(missing_ok=True)
        raise
    print(f'Exported {a.output} ({a.output.stat().st_size/1024**3:.2f} GiB). Transfer directly to host; do not commit it.')

if __name__ == '__main__':
    main()
