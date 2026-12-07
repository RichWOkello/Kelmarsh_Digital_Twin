"""Chronological model comparison, residual calibration and causal alarm scoring."""
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.compose import TransformedTargetRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from source.features import INPUTS, TARGETS, feature_matrix
from source.sequence_model import TemperatureSequenceModel, torch_library
SEED = 42
NEURAL_NETWORK_ITERATION_LIMIT = 1000
NEURAL_NETWORK_TOLERANCE = 0.0001
NEURAL_NETWORK_PATIENCE = 30
TRAIN_END = pd.Timestamp('2021-01-01', tz='UTC')
VALIDATION_END = pd.Timestamp('2022-01-01', tz='UTC')
SCALE_END = pd.Timestamp('2022-07-01', tz='UTC')
TEST_START = pd.Timestamp('2023-01-01', tz='UTC')

class PowerCurve:
    """Half-metre-per-second binned median; no extrapolation outside fitted bins."""

    def fit(self, x, y):
        self.bins = pd.Series(np.asarray(y)).groupby(np.floor(np.asarray(x.wind_speed) * 2)).median()
        return self

    def predict(self, x):
        return np.floor(x.wind_speed * 2).map(self.bins).to_numpy()

def metrics(y, prediction):
    """Measure errors only where both observations and predictions exist."""
    mask = np.isfinite(y) & np.isfinite(prediction)
    if mask.sum() < 2:
        return {
            'rows': int(mask.sum()),
            'mean_absolute_error': None,
            'root_mean_squared_error': None,
            'coefficient_of_determination': None}
    a, b = (np.asarray(y)[mask], np.asarray(prediction)[mask])
    return {
        'rows': int(mask.sum()),
        'mean_absolute_error': float(mean_absolute_error(a, b)),
        'root_mean_squared_error': float(np.sqrt(mean_squared_error(a, b))),
        'coefficient_of_determination': float(r2_score(a, b))}

def predict_model(model, frame, pitch):
    """Dispatch to the correct prediction method, retaining missing observations."""
    if isinstance(model, TemperatureSequenceModel):
        return model.predict_frame(frame)
    x = feature_matrix(frame, pitch)
    valid = x.notna().all(axis=1)
    out = pd.Series(np.nan, index=frame.index)
    if valid.any():
        out.loc[valid] = model.predict(x.loc[valid])
    return out

def make_neural_network():
    """Build a scaled neural network using a fixed stopping policy."""
    network = MLPRegressor(
        hidden_layer_sizes=(48, 24),
        max_iter=NEURAL_NETWORK_ITERATION_LIMIT,
        tol=NEURAL_NETWORK_TOLERANCE,
        n_iter_no_change=NEURAL_NETWORK_PATIENCE,
        random_state=SEED,
        early_stopping=False)
    return TransformedTargetRegressor(
        regressor=make_pipeline(StandardScaler(), network),
        transformer=StandardScaler())

def fit_candidate(name, model, features, target):
    """Fit one candidate and record the neural network stopping outcome."""
    diagnostics = {
        'iterations_used': None,
        'iteration_limit': None,
        'converged': None,
        'convergence_warning': None}
    if name != 'neural network':
        model.fit(features, target)
        return diagnostics
    # Reissue captured warnings so non-convergence is never hidden.
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always', ConvergenceWarning)
        model.fit(features, target)
    network = model.regressor_.named_steps['mlpregressor']
    convergence_messages = []
    for warning in captured:
        if issubclass(warning.category, ConvergenceWarning):
            convergence_messages.append(str(warning.message))
        warnings.warn_explicit(warning.message, warning.category, warning.filename, warning.lineno)
    diagnostics['iterations_used'] = int(network.n_iter_)
    diagnostics['iteration_limit'] = int(network.max_iter)
    diagnostics['converged'] = network.n_iter_ < network.max_iter and (not convergence_messages)
    diagnostics['convergence_warning'] = ' | '.join(convergence_messages) or None
    return diagnostics

def conventional_candidates(target):
    """Create the baseline, tree and fully connected network candidates."""
    candidates = []
    if target == 'power':
        candidates.append(('binned power curve', PowerCurve(), True))
    for pitch in (True, False):
        gradient = HistGradientBoostingRegressor(
            max_iter=120,
            max_leaf_nodes=31,
            random_state=SEED,
            early_stopping=False,
        )
        candidates.append(('gradient boosting', gradient, pitch))
        candidates.append(('neural network', make_neural_network(), pitch))
    return candidates


def add_sequence_candidates(target, training, validation, complete_validation,
                            min_rows, candidates, diagnostics, predictions, omitted):
    """Add optional thermal candidates using uninterrupted healthy windows."""
    for pitch in (True, False):
        sequence = TemperatureSequenceModel(pitch)
        try:
            diagnostic = sequence.fit_frame(training, target, min_rows)
        except ValueError as error:
            if str(error) != 'Insufficient healthy temperature training windows':
                raise
            omitted.append(dict(target=target, reason=str(error),
                                model='long short-term memory network', pitch=pitch))
            continue
        prediction = sequence.predict_frame(validation, validation.fit_eligible)
        prediction = prediction.reindex(complete_validation.index)
        if prediction.notna().sum() < min_rows:
            omitted.append(dict(target=target, model='long short-term memory network',
                                reason='insufficient sequence validation coverage', pitch=pitch))
            continue
        candidates.append(('long short-term memory network', sequence, pitch))
        diagnostics.append(diagnostic)
        predictions.append(prediction)


def rank_candidates(target, validation, candidates, predictions, diagnostics, min_rows):
    """Compare every candidate on the intersection of available validation rows."""
    shared = pd.concat(predictions, axis=1).notna().all(axis=1)
    if shared.sum() < min_rows:
        raise ValueError(f'Insufficient shared comparison coverage for {target}')
    records = []
    rankings = []
    for (name, model, pitch), prediction, diagnostic in zip(
        candidates, predictions, diagnostics
    ):
        result = metrics(validation.loc[shared, target], prediction.loc[shared])
        records.append(dict(target=target, model=name, pitch=pitch,
                            partition='validation', **result, **diagnostic))
        rankings.append(result['mean_absolute_error'])
    name, model, pitch = candidates[int(np.argmin(rankings))]
    for record in records:
        record['selected'] = record['model'] == name and record['pitch'] == pitch
    return {'model': model, 'name': name, 'pitch': pitch}, records


def fit_turbine(frame, min_rows=500, enable_sequence=False):
    """Fit early data and rank candidate models on shared chronological validation rows."""
    if enable_sequence:
        torch_library()
    records = []
    fitted = {}
    omitted = []
    full_training = frame.loc[frame.index < TRAIN_END]
    validation_period = (frame.index >= TRAIN_END) & (frame.index < VALIDATION_END)
    full_validation = frame.loc[validation_period]
    for target in TARGETS:
        if target not in frame:
            omitted.append({'target': target, 'reason': 'signal not selected'})
            continue
        complete = frame[INPUTS + [target]].notna().all(axis=1)
        train = frame.loc[(frame.index < TRAIN_END) & frame.fit_eligible & complete]
        validation = frame.loc[validation_period & frame.fit_eligible & complete]
        if len(train) < min_rows or len(validation) < min_rows:
            omitted.append(dict(target=target, reason='insufficient chronological coverage',
                                train=len(train), validation=len(validation)))
            continue
        # Bound computational cost using only the early training partition.
        train = train.sample(min(len(train), 60000), random_state=SEED).sort_index()
        candidates = conventional_candidates(target)
        predictions = []
        diagnostics = []
        for name, model, pitch in candidates:
            features = feature_matrix(train, pitch)
            diagnostics.append(fit_candidate(name, model, features, train[target]))
            predictions.append(predict_model(model, validation, pitch))
        if enable_sequence and 'temperature' in target:
            add_sequence_candidates(target, full_training, full_validation, validation,
                                    min_rows, candidates, diagnostics, predictions, omitted)
        fitted[target], comparison = rank_candidates(
            target, validation, candidates, predictions, diagnostics, min_rows
        )
        records.extend(comparison)
    if 'power' not in fitted or 'rotor_speed' not in fitted:
        raise ValueError('Power and rotor speed must have sufficient training and validation coverage')
    return fitted, records, omitted


def residuals(frame, models):
    """Subtract the expected response from the measured response."""
    output = frame.copy()
    for target, entry in models.items():
        output['expected_' + target] = predict_model(entry['model'], frame, entry['pitch'])
        output['residual_' + target] = output[target] - output['expected_' + target]
    return output

def residual_scale(frame, targets):
    """Estimate robust residual centres and scales on early calibration data only."""
    baseline = frame.loc[(frame.index >= VALIDATION_END) & (frame.index < SCALE_END) & frame.fit_eligible]
    scale = {}
    for target in targets:
        v = baseline['residual_' + target].dropna()
        if len(v) < 500:
            raise ValueError(f'Insufficient early calibration data for {target}')
        center = float(v.median())
        floor = 5 if target == 'power' else 0.1 if target == 'rotor_speed' else 0.25
        scale[target] = {'center': center, 'scale': max(float((v - center).abs().median() * 1.4826), floor)}
    return scale

def scores(frame, scale, eligible=None):
    """Only complete calibrated target sets are scored; no missingness-induced threshold shift."""
    frame = frame.copy()
    names = []
    for target, stats in scale.items():
        name = 'standardized_' + target
        names.append(name)
        frame[name] = (frame['residual_' + target] - stats['center']) / stats['scale']
    frame['instant_score'] = frame[names].abs().mean(axis=1, skipna=False)
    eligible = frame.eligible if eligible is None else eligible
    valid = eligible & frame.instant_score.notna()
    frame['instant_score'] = frame.instant_score.where(valid)
    # Break smoothing at gaps and non-operating intervals.
    reset = (frame.index.to_series().diff() != pd.Timedelta(minutes=10)) | ~valid | ~valid.shift(fill_value=False)
    groups = reset.cumsum()
    frame['score'] = frame.instant_score.groupby(groups).transform(lambda x: x.ewm(
        span=36,
        adjust=False,
        min_periods=6).mean())
    for target in scale:
        frame['contribution_' + target] = frame['standardized_' + target].abs().where(valid).groupby(groups).transform(lambda x: x.ewm(
            span=36,
            adjust=False,
            min_periods=6).mean()) / len(scale)
    return frame

def calibrate(frame):
    """Estimate alarm thresholds from the later calibration partition and daily blocks."""
    data = frame.loc[
        (frame.index >= SCALE_END) & (frame.index < TEST_START) & frame.fit_eligible,
        'score'].dropna()
    if len(data) < 500:
        raise ValueError('Insufficient independent threshold calibration observations')
    amber = float(data.quantile(0.99))
    red = max(float(data.quantile(0.995)), amber + 1e-09)
    groups = [v.to_numpy() for _, v in data.groupby(data.index.floor('D')) if len(v) >= 36]
    rng = np.random.default_rng(SEED)
    estimates = []
    if len(groups) >= 14:
        for _ in range(100):
            estimates.append(float(np.quantile(
                np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]),
                0.995)))
    return {
        'amber': amber,
        'red': red,
        'persistence': 6,
        'calibration_rows': len(data),
        'red_bootstrap_interval': np.quantile(estimates, [0.025, 0.975]).tolist() if estimates else None}

def alarms(frame, threshold):
    """Require consecutive threshold exceedances before declaring an alarm."""
    frame = frame.copy()
    above = frame.score.ge(threshold['red']) & frame.score.notna()
    reset = ~above | ~above.shift(fill_value=False) | (frame.index.to_series().diff() != pd.Timedelta(minutes=10))
    count = above.groupby(reset.cumsum()).cumsum()
    frame['alarm'] = above & count.ge(threshold['persistence'])
    frame['alarm_start'] = frame.alarm & (~frame.alarm.shift(fill_value=False) | (frame.index.to_series().diff() != pd.Timedelta(minutes=10)))
    frame['health'] = np.select(
        [frame.alarm, frame.score.ge(threshold['amber']), frame.score.notna()],
        ['red', 'amber', 'green'],
        default='grey')
    return frame

def fleet_reference(frames):
    """Leave one turbine out; compare standardized residuals only while peers are generating."""
    for target in TARGETS:
        column = 'standardized_' + target
        matrix = pd.concat(
            {t: f[column].where(f.eligible) for t, f in frames.items() if column in f},
            axis=1) if any((column in f for f in frames.values())) else None
        if matrix is None:
            continue
        for turbine, f in frames.items():
            if turbine not in matrix:
                continue
            peers = matrix.drop(columns=turbine).copy()
            for other in peers.columns:
                generating = frames[other].power.gt(100) & frames[other].rotor_speed.gt(0)
                peers[other] = peers[other].where(generating.reindex(peers.index, fill_value=False))
            reference = peers.median(axis=1).where(peers.notna().sum(axis=1) >= 3)
            f['peer_difference_' + target] = (matrix[turbine] - reference).reindex(f.index)
    return frames
