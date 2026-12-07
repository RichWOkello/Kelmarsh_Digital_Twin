"""Artificial unit-test fixtures only: never exported as operational data."""
import numpy as np
import pandas as pd
from source.events import align, normalize_events, training_guard
from source.features import feature_matrix, normalize
from source.model_training import PowerCurve, scores, alarms, fleet_reference, fit_turbine, residuals, calibrate
from source.evaluation import evaluate
from source.geometry import layout

def times(n=12, start='2023-02-01'):
    return pd.date_range(start, periods=n, freq='10min', tz='UTC')

def frame(n=12):
    return pd.DataFrame(
        {'wind_speed': 8.0, 'wind_direction': 270.0, 'ambient_temperature': 15.0, 'pitch_a': 0.0, 'power': 800.0, 'rotor_speed': 10.0},
        index=times(n))

def test_direction_wrap():
    f = frame(2)
    f['wind_direction'] = [0, 360]
    x = feature_matrix(f)
    np.testing.assert_allclose(x.iloc[0], x.iloc[1], atol=1e-12)

def test_physical_screen_no_imputation():
    f = normalize(pd.DataFrame({'Wind': [-1, 8, 100]}), {'wind_speed': {'header': 'Wind', 'scale': 1}})
    assert f.wind_speed.isna().tolist() == [True, False, True]

def test_event_overlap_priority_and_low_power_monitoring():
    f = frame()
    f.iloc[0, f.columns.get_loc('power')] = 5
    e = pd.DataFrame({
        'start': [times()[1], times()[2] + pd.Timedelta(minutes=5)],
        'end': [times()[5], times()[3] + pd.Timedelta(minutes=5)],
        'category': ['maintenance', 'fault']})
    result = align(f, e, True, True)
    assert result.state.iloc[:6].tolist() == ['normal', 'maintenance', 'fault', 'fault', 'maintenance', 'normal']
    assert result.eligible.iloc[0]
    assert not training_guard(result, e).iloc[0]

def test_unlogged_unknown_without_review():
    f = align(frame(), pd.DataFrame(columns=['start', 'end', 'category']))
    assert f.state.eq('unknown').all()
    assert not f.eligible.any()

def test_unmapped_code_is_unknown():
    raw = pd.DataFrame({'s': ['2023-01-01T00:00Z'], 'e': ['2023-01-01T01:00Z'], 'c': ['not mapped']})
    s = {'start': 's', 'end': 'e', 'code': 'c', 'description': '', 'code_categories': {'1': 'normal'}}
    assert normalize_events(raw, s, 1, 'fixture').category.iloc[0] == 'unknown'

def test_power_curve_no_extrapolation():
    x = pd.DataFrame({'wind_speed': [5.0, 5.1, 6.0]})
    m = PowerCurve().fit(x, [100, 200, 300])
    np.testing.assert_allclose(
        m.predict(pd.DataFrame({'wind_speed': [5.2, 6.0, 20.0]})),
        [150, 300, np.nan],
        equal_nan=True)

def test_score_causal_and_gap_reset():
    f = frame(40)
    f['eligible'] = True
    f['residual_power'] = 20.0
    f['residual_rotor_speed'] = 1.0
    scale = {'power': {'center': 0, 'scale': 10}, 'rotor_speed': {'center': 0, 'scale': 1}}
    a = scores(f, scale)
    b = scores(f.iloc[:20], scale)
    pd.testing.assert_series_equal(a.score.iloc[:20], b.score)
    assert a.score.iloc[:5].isna().all()
    assert a.score.iloc[5] == 1.5
    f.loc[f.index[20], 'eligible'] = False
    c = scores(f, scale)
    assert c.score.iloc[20:26].isna().all()
    assert c.score.iloc[26] == 1.5
    np.testing.assert_allclose(a.score, a.contribution_power + a.contribution_rotor_speed, equal_nan=True)

def test_persistence_and_episode_start():
    f = frame(12)
    f['score'] = [0, 3, 3, 3, 3, 3, 3, 3, 0, 3, 3, 3]
    a = alarms(f, {'amber': 2, 'red': 3, 'persistence': 6})
    assert a.alarm_start.sum() == 1
    assert a.alarm_start.iloc[6]
    assert not a.alarm.iloc[10]

def test_leave_one_out_excludes_target_and_idle_peers():
    frames = {t: frame(4).assign(eligible=True, standardized_power=float(t)) for t in range(1, 7)}
    frames[1]['standardized_power'] = 100.0
    frames[6]['eligible'] = False
    fleet_reference(frames)
    assert frames[1].peer_difference_power.iloc[0] == 96.5

def test_fault_evaluation_counts_missed_and_false_alarm():
    ix = times(60 * 144, '2023-01-01')
    f = pd.DataFrame(
        {'eligible': True, 'score': 1.0, 'alarm_start': False, 'power': 100.0, 'expected_power': 100.0},
        index=ix)
    f.loc[ix[100], 'alarm_start'] = True
    f.loc[pd.Timestamp('2023-02-06', tz='UTC'), 'alarm_start'] = True
    e = pd.DataFrame({
        'start': [pd.Timestamp('2023-02-15', tz='UTC')],
        'end': [pd.Timestamp('2023-02-15 01:00', tz='UTC')],
        'category': ['fault'],
        'description': ['fixture']})
    s, details, _ = evaluate(f, e, 1, ['power'])
    assert s['detected_failures'] == 1 and s['false_alarm_episodes'] == 1
    assert details[0]['lead_days'] == 9

def test_geometry_preserves_hub_heights_and_north():
    f = pd.DataFrame({
        'id': range(1, 7),
        'lat': [52.4 + i * 0.001 for i in range(6)],
        'lon': [-0.9] * 6,
        'elev': [100 + i for i in range(6)],
        'hub': [78.5, 78.5, 68.5, 78.5, 78.5, 68.5]})
    s = {
        'id': 'id',
        'latitude': 'lat',
        'longitude': 'lon',
        'elevation': 'elev',
        'hub_height': 'hub',
        'elevation_datum': 'test'}
    g = layout(f, s)
    assert g['turbines'][0]['z'] > g['turbines'][-1]['z']
    assert g['turbines'][2]['hub_height'] == 68.5
    assert g['terrain'] is None

def test_model_training_and_prediction_smoke():
    rng = np.random.default_rng(42)
    ix = times(100, '2020-06-01').append(times(100, '2021-06-01'))
    w = rng.uniform(4, 12, len(ix))
    f = pd.DataFrame(
        {'wind_speed': w,
         'wind_direction': rng.uniform(0, 360, len(ix)),
         'ambient_temperature': rng.uniform(10, 20, len(ix)),
         'pitch_a': rng.uniform(0, 2, len(ix)),
         'power': w ** 3,
         'rotor_speed': w,
         'fit_eligible': True},
        index=ix)
    models, records, omitted = fit_turbine(f, min_rows=20)
    assert {'power', 'rotor_speed'} <= models.keys()
    assert {r['model'] for r in records} == {'binned power curve', 'gradient boosting', 'neural network'}
    r = residuals(f, models)
    assert r.expected_power.notna().any()
    assert omitted

def test_threshold_uses_calibration_only():
    f = pd.DataFrame({'fit_eligible': True, 'score': np.linspace(0, 1, 1000)}, index=times(1000, '2022-08-01'))
    g = pd.concat([f, pd.DataFrame({'fit_eligible': True, 'score': 100000.0}, index=times(10, '2023-01-01'))])
    assert calibrate(f) == calibrate(g)

def test_end_timestamp_convention():
    f = frame()
    e = pd.DataFrame({'start': [f.index[1]], 'end': [f.index[2]], 'category': ['fault']})
    r = align(f, e, True, True, 'end')
    assert r.state.iloc[1] == 'normal'
    assert r.state.iloc[2] == 'fault'
    assert r.index.equals(f.index)
