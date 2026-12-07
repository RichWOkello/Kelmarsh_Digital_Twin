"""Run two isolated builds using original and independently reconstructed measurements."""
import argparse
from pathlib import Path

import pandas as pd

from scripts.build_project import build
from source.acquisition import ROOT


def compare_tables(original, reference, keys):
    """Keep unmatched records visible and suffix every source-dependent measurement."""
    return original.merge(reference, on=keys, how='outer',
                          suffixes=('_original', '_reference'), indicator=True,
                          validate='one_to_one')


def run(output, enable_sequence=False):
    """Use one reviewed configuration and unchanged chronological boundaries for both runs."""
    raw = ROOT / 'data/raw'
    audit = ROOT / 'data/audited/full'
    review = ROOT / 'config/review.json'
    output.mkdir(parents=True, exist_ok=True)
    for source in ('original', 'reference'):
        build(raw, audit, review, output / source,
              measurement_source=source, enable_sequence=enable_sequence)
    for filename, keys in (
        ('evaluation.csv', ['turbine']),
        ('failures.csv', ['turbine', 'failure_start']),
        ('model_metrics.csv', ['turbine', 'target', 'partition', 'model', 'pitch']),
    ):
        first = pd.read_csv(output / 'original' / filename)
        second = pd.read_csv(output / 'reference' / filename)
        comparison = compare_tables(first, second, keys)
        comparison.to_csv(output / ('comparison_' + filename), index=False)
    print('Both complete releases compared. Inspect all unmatched records and coverage.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/sensitivity')
    parser.add_argument('--enable-sequence', action='store_true')
    arguments = parser.parse_args()
    run(arguments.output, arguments.enable_sequence)
