"""Optional temperature prediction using chronological, uninterrupted windows."""
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from source.features import feature_matrix


def window_rows(frame, pitch, length=12, eligible=None):
    """Return windows and their ending positions without crossing missing intervals."""
    features = feature_matrix(frame, pitch).to_numpy(dtype=np.float32)
    if not frame.index.is_monotonic_increasing or frame.index.has_duplicates:
        raise ValueError('Sequence input must have unique ordered timestamps')
    valid = np.isfinite(features).all(axis=1)
    if eligible is not None:
        valid &= np.asarray(eligible, dtype=bool)
    consecutive = np.asarray(frame.index.to_series().diff().eq(pd.Timedelta(minutes=10)))
    if len(frame) < length:
        return np.empty((0, length, features.shape[1]), dtype=np.float32), np.array([], dtype=int)
    valid_windows = np.lib.stride_tricks.sliding_window_view(valid, length).all(axis=1)
    if length > 1:
        uninterrupted = np.lib.stride_tricks.sliding_window_view(consecutive[1:], length - 1).all(axis=1)
        valid_windows &= uninterrupted
    starts = np.flatnonzero(valid_windows)
    windows = np.lib.stride_tricks.sliding_window_view(features, length, axis=0)
    return windows[starts].transpose(0, 2, 1).copy(), starts + length - 1


def torch_library():
    """Load the optional library only when a sequence model is requested."""
    try:
        import torch
    except (ImportError, OSError) as error:
        raise RuntimeError('Install the optional sequence requirements before enabling this model') from error
    return torch


def make_network(torch, width):
    """Construct a small recurrent network followed by a single temperature output."""
    class TemperatureNetwork(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.recurrent = torch.nn.LSTM(width, 24, batch_first=True)
            self.output = torch.nn.Linear(24, 1)

        def forward(self, features):
            sequence, _ = self.recurrent(features)
            return self.output(sequence[:, -1]).squeeze(-1)

    return TemperatureNetwork()


class TemperatureSequenceModel:
    """Store fitted scalers and numerical weights, not a pickled local network class."""
    def __init__(self, pitch, length=12, epochs=40, seed=42):
        self.pitch = pitch
        self.length = length
        self.epochs = epochs
        self.seed = seed

    def fit_frame(self, frame, target, min_rows=500):
        """Train only on complete healthy training windows, with training loss patience."""
        torch = torch_library()
        torch.manual_seed(self.seed)
        windows, ends = window_rows(frame, self.pitch, self.length, frame.fit_eligible)
        values = frame[target].to_numpy()[ends]
        valid = np.isfinite(values)
        windows, values = windows[valid], values[valid]
        if len(values) < min_rows:
            raise ValueError('Insufficient healthy temperature training windows')
        generator = np.random.default_rng(self.seed)
        chosen = generator.choice(len(values), min(60000, len(values)), replace=False)
        windows, values = windows[chosen], values[chosen]
        self.width = windows.shape[-1]
        self.input_scaler = StandardScaler().fit(windows.reshape(-1, self.width))
        self.target_scaler = StandardScaler().fit(values.reshape(-1, 1))
        inputs = torch.from_numpy(self.input_scaler.transform(windows.reshape(
            -1,
            self.width)).reshape(windows.shape).astype(np.float32))
        targets = torch.from_numpy(self.target_scaler.transform(values.reshape(-1, 1)).ravel().astype(np.float32))
        network = make_network(torch, self.width)
        optimizer = torch.optim.Adam(network.parameters(), lr=0.001)
        loss_function = torch.nn.MSELoss()
        best_loss = float('inf')
        best_weights = None
        stale = 0
        for epoch in range(self.epochs):
            network.train()
            total = 0.0
            for indices in torch.randperm(len(targets)).split(256):
                optimizer.zero_grad()
                loss = loss_function(network(inputs[indices]), targets[indices])
                loss.backward()
                optimizer.step()
                total += float(loss.detach()) * len(indices)
            average = total / len(targets)
            if not np.isfinite(average):
                raise ValueError('Non-finite sequence training loss')
            if average < best_loss - 0.0001:
                best_loss = average
                best_weights = {
                    key: value.detach().cpu().numpy().copy() for key,
                    value in network.state_dict().items()}
                stale = 0
            else:
                stale += 1
            if stale >= 5:
                break
        self.weights = best_weights
        return {'iterations_used': epoch + 1, 'iteration_limit': self.epochs,
                'converged': stale >= 5 and epoch + 1 < self.epochs,
                'convergence_warning': None if stale >= 5 and epoch + 1 < self.epochs else 'Epoch limit reached before stopping policy was satisfied'}

    def predict_frame(self, frame, eligible=None):
        """Predict only window ends with complete preceding measurements."""
        result = pd.Series(np.nan, index=frame.index)
        windows, ends = window_rows(frame, self.pitch, self.length, eligible)
        if not len(ends):
            return result
        torch = torch_library()
        network = make_network(torch, self.width)
        network.load_state_dict({key: torch.from_numpy(value) for key, value in self.weights.items()})
        network.eval()
        with torch.no_grad():
            for start in range(0, len(ends), 4096):
                batch = windows[start:start + 4096]
                scaled = self.input_scaler.transform(batch.reshape(-1, self.width)).reshape(batch.shape)
                prediction = network(torch.from_numpy(scaled.astype(np.float32))).numpy()
                result.iloc[ends[start:start + 4096]] = self.target_scaler.inverse_transform(prediction.reshape(
                    -1,
                    1)).ravel()
        return result
