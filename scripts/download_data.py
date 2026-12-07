"""Run from the project root. Only requested years are downloaded."""
import argparse
from source.acquisition import ROOT, manifest, acquire

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--years', nargs='+', type=int, choices=range(2016, 2025), default=[])
    parser.add_argument('--all', action='store_true', help='Download every turbine archive (several gigabytes).')
    parser.add_argument('--meters', action='store_true', help='Include optional farm metering archives.')
    parser.add_argument('--raw', type=str, default=str(ROOT/'data/raw'))
    args = parser.parse_args()
    for entry in manifest()['files']:
        if entry['kind'] == 'metadata' or entry.get('year') in args.years or (args.all and entry['kind']=='measurements_and_events') or (args.meters and entry['kind']=='optional_meter'):
            print('Verifying or downloading', entry['name'], flush=True)
            print(acquire(entry, args.raw), flush=True)

if __name__ == '__main__':
    main()
