"""Check real-data coverage before fitting any model."""
from pathlib import Path
import json
import pandas as pd
from source.acquisition import ROOT
from source.features import INPUTS, TARGETS
from source.model_training import TRAIN_END, VALIDATION_END, SCALE_END, TEST_START
from scripts.build_project import load_review, event_table, load_turbine


def main():
    """Reuse the audited files and report eligible complete rows by partition."""
    raw = ROOT / 'data/raw'
    audit = ROOT / 'data/audited/full'
    review = load_review(ROOT / 'config/review.json', raw, audit, coverage_check_only=True)
    events = event_table(raw, review)
    print(f'Event entries loaded: {len(events)}', flush=True)
    rows = []
    for turbine in range(1, 7):
        print(f'Checking turbine {turbine}', flush=True)
        frame, _ = load_turbine(audit, turbine, review['signal_sources'],
                                events[events.turbine.eq(turbine)], review)
        partitions = {
            'training': frame.index < TRAIN_END,
            'validation': (frame.index >= TRAIN_END) & (frame.index < VALIDATION_END),
            'residual_scale': (frame.index >= VALIDATION_END) & (frame.index < SCALE_END),
            'threshold': (frame.index >= SCALE_END) & (frame.index < TEST_START),
        }
        for target in TARGETS:
            if target not in frame:
                continue
            complete = frame[INPUTS + [target]].notna().all(axis=1)
            row = {'turbine': turbine, 'target': target}
            for name, mask in partitions.items():
                row[name] = int((mask & frame.fit_eligible & complete).sum())
            rows.append(row)
    table = pd.DataFrame(rows)
    destination = ROOT / 'reports/training_readiness.csv'
    table.to_csv(destination, index=False)
    print(table.to_string(index=False), flush=True)
    required = table[table.target.isin(['power', 'rotor_speed'])]
    if len(required) != 12 or (required[['training', 'validation', 'residual_scale', 'threshold']] < 500).any().any():
        raise SystemExit('Insufficient eligible coverage. Review the report; do not change the split after seeing test outcomes.')
    print(f'Basic coverage check passed: {destination}. Actual common model rows and smoothed calibration coverage remain to be measured.')


if __name__ == '__main__':
    main()
