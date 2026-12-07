"""Measure where training coverage disappears without changing project rules."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pandas as pd

from source.acquisition import ROOT
from source.features import INPUTS, TARGETS
from source.events import REVIEWED_REVERSED_BASIS
from source.model_training import TRAIN_END, VALIDATION_END, SCALE_END, TEST_START
from scripts.build_project import load_review, event_table, load_turbine


def buffered_mask(index, events, days):
    """Mark the union of exclusion intervals without repeatedly scanning rows."""
    difference = np.zeros(len(index) + 1, dtype=np.int64)
    if len(events):
        left = index.searchsorted(events.start - pd.Timedelta(days=days), side='left')
        right = index.searchsorted(events.end + pd.Timedelta(days=1), side='left')
        valid = right > left
        np.add.at(difference, left[valid], 1)
        np.add.at(difference, right[valid], -1)
    return np.cumsum(difference[:-1]) > 0


def guarded_events(events):
    """Use the existing project policy, including the reviewed reversed event."""
    selected = events.category.isin(['fault', 'forced_stop', 'maintenance'])
    if 'endpoint_basis' in events:
        selected |= events.endpoint_basis.eq(REVIEWED_REVERSED_BASIS)
    return events.loc[selected]


def partition_rows(frame, events, turbine):
    """Count successive exclusions on the four existing fitting partitions."""
    rows = []
    states = []
    lower = frame.index.min()
    boundaries = [
        ('training', TRAIN_END),
        ('validation', VALIDATION_END),
        ('residual_scale', SCALE_END),
        ('threshold', TEST_START),
    ]
    for name, upper in boundaries:
        local = frame.loc[(frame.index >= lower) & (frame.index < upper)]
        lower = upper
        earlier = events.loc[events.start < upper]
        guarded = guarded_events(earlier)
        normal = local.state.eq('normal')
        wind = local.wind_speed.between(3.5, 25)
        generating = local.power.gt(100) & local.rotor_speed.gt(0)
        boundary = local.index < upper - pd.Timedelta(days=14)
        for state, count in local.state.value_counts().items():
            states.append(dict(turbine=turbine, partition=name, state=state,
                               rows=int(count)))
        masks = {days: buffered_mask(local.index, guarded, days)
                 for days in (0, 1, 3, 7, 14)}
        for target in TARGETS:
            if target not in local:
                continue
            complete = local[INPUTS + [target]].notna().all(axis=1)
            candidate = complete & local.eligible & generating
            baseline = candidate & boundary
            row = dict(
                turbine=turbine, partition=name, target=target,
                total_rows=len(local),
                complete_inputs_and_target=int(complete.sum()),
                complete_and_normal=int((complete & normal).sum()),
                complete_normal_and_wind=int((complete & normal & wind).sum()),
                complete_eligible_generating=int(candidate.sum()),
                after_partition_boundary=int(baseline.sum()),
                actual_fit_eligible=int((complete & local.fit_eligible).sum()),
                guarded_event_count=len(guarded),
            )
            for days, mask in masks.items():
                row[f'counterfactual_{days}_day_preceding_buffer'] = int((baseline & ~mask).sum())
            row['matches_current_guard'] = (
                row['actual_fit_eligible'] == row['counterfactual_14_day_preceding_buffer']
            )
            for category in ('fault', 'forced_stop', 'maintenance', 'unknown'):
                mask = buffered_mask(local.index, guarded.loc[guarded.category.eq(category)], 14)
                row[f'excluded_by_{category}_buffer'] = int((baseline & mask).sum())
            rows.append(row)
    return rows, states


def main():
    """Write small diagnostic reports from the existing audited measurements."""
    raw = ROOT / 'data/raw'
    audit = ROOT / 'data/audited/full'
    report = ROOT / 'reports'
    report.mkdir(exist_ok=True)
    print('Checking existing review and source integrity...', flush=True)
    review = load_review(ROOT / 'config/review.json', raw, audit, coverage_check_only=True)
    print('Loading recorded events...', flush=True)
    events = event_table(raw, review)
    before_test = events.loc[events.start < TEST_START].copy()
    event_counts = (before_test.groupby(['turbine', 'category', 'endpoint_basis'])
                    .size().rename('count').reset_index())
    event_counts.to_csv(report / 'coverage_event_counts.csv', index=False)
    durations = before_test.copy()
    durations['exclusion_hours'] = ((durations.end.clip(upper=TEST_START) - durations.start)
                                    .dt.total_seconds() / 3600)
    (durations.sort_values('exclusion_hours', ascending=False).groupby('turbine').head(30)
     .to_csv(report / 'coverage_long_intervals.csv', index=False))
    rows, states, signals = [], [], []
    for turbine in range(1, 7):
        print(f'Checking turbine {turbine} of 6 using existing audited files...', flush=True)
        frame, disposition = load_turbine(audit, turbine, review['signal_sources'],
                                         events.loc[events.turbine.eq(turbine)], review)
        signals.extend(item for item in disposition if item['year'] < 2023)
        extra_rows, extra_states = partition_rows(frame, before_test.loc[before_test.turbine.eq(turbine)], turbine)
        rows.extend(extra_rows)
        states.extend(extra_states)
        table = pd.DataFrame(rows)
        table.to_csv(report / 'coverage_exclusion_steps.csv', index=False)
        pd.DataFrame(states).to_csv(report / 'coverage_operating_states.csv', index=False)
        pd.DataFrame(signals).to_csv(report / 'coverage_signal_disposition.csv', index=False)
        power = table.loc[table.turbine.eq(turbine) & table.target.eq('power')]
        print(power[['partition', 'complete_inputs_and_target', 'complete_normal_and_wind',
                     'after_partition_boundary', 'actual_fit_eligible']].to_string(index=False), flush=True)
        del frame
    names = ['coverage_exclusion_steps.csv', 'coverage_operating_states.csv',
             'coverage_signal_disposition.csv', 'coverage_event_counts.csv', 'coverage_long_intervals.csv']
    destination = ROOT / 'Kelmarsh_Coverage_Diagnostics.zip'
    with ZipFile(destination, 'w', compression=ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(report / name, name)
    print(f'Diagnostics saved: {destination}', flush=True)
    print('No model fitted. No split, buffer, approval, or source files changed.', flush=True)


if __name__ == '__main__':
    main()
