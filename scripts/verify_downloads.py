"""Independently verify the local requested archives against the published manifest."""
import argparse
from source.acquisition import ROOT, manifest, verified


def main():
    """Print one verification outcome for every required local file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--years', nargs='+', type=int, default=[2016])
    parser.add_argument('--all', action='store_true')
    arguments = parser.parse_args()
    success = True
    for entry in manifest()['files']:
        if entry['kind'] == 'metadata' or (
            entry['kind'] == 'measurements_and_events'
            and (arguments.all or entry['year'] in arguments.years)
        ):
            result = verified(ROOT / 'data/raw' / entry['name'], entry)
            print(entry['name'], 'verified' if result else 'missing or checksum mismatch')
            success &= result
    if not success:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
