import importlib.util
import logging
import math
import os
import random
import time
import numpy as np

logger = logging.getLogger("traffic.ai.lstm")

HAS_TORCH = importlib.util.find_spec("torch") is not None
torch = None
nn = None
optim = None
PyTorchLSTM = None


def _ensure_torch_loaded():
    global torch, nn, optim, PyTorchLSTM, HAS_TORCH
    if PyTorchLSTM is not None:
        return True
    try:
        import torch as _torch
        import torch.nn as _nn
        import torch.optim as _optim

        torch = _torch
        nn = _nn
        optim = _optim
        HAS_TORCH = True

        class _PyTorchLSTM(_nn.Module):
            def __init__(self, input_size=1, hidden_size=32, num_layers=1, output_size=1):
                super().__init__()
                self.hidden_size = hidden_size
                self.num_layers = num_layers
                self.lstm = _nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
                self.fc = _nn.Linear(hidden_size, output_size)

            def forward(self, x):
                h0 = _torch.zeros(self.num_layers, x.size(0), self.hidden_size, device=x.device)
                c0 = _torch.zeros(self.num_layers, x.size(0), self.hidden_size, device=x.device)
                out, _ = self.lstm(x, (h0, c0))
                return self.fc(out[:, -1, :])

        PyTorchLSTM = _PyTorchLSTM
        return True
    except ImportError:
        HAS_TORCH = False
        return False


class LSTMPredictor:
    """
    Traffic density forecaster supporting:
    1. PyTorch LSTM trained on chronologically split historical density sequences (normalized [0, 100] -> [0, 1]).
    2. DiurnalCyclicalFallback when simulation mode is enabled, PyTorch is unavailable, or sequence length < 12.
    """

    DEFAULT_WEIGHTS_PATH = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "weights", "lstm_traffic.pt"
    )

    def __init__(self, force_simulation=False, weights_path=None):
        self.force_simulation = force_simulation
        self.weights_path = weights_path or self.DEFAULT_WEIGHTS_PATH
        self.device = "cpu"
        self.pytorch_model = None

        if HAS_TORCH and not force_simulation and _ensure_torch_loaded():
            try:
                self.device = "cuda" if torch.cuda.is_available() else "cpu"
                self.pytorch_model = PyTorchLSTM().to(self.device)
                if os.path.exists(self.weights_path):
                    state_dict = torch.load(self.weights_path, map_location=self.device, weights_only=True)
                    self.pytorch_model.load_state_dict(state_dict)
                    logger.info("Loaded saved PyTorch LSTM weights from %s", self.weights_path)
                else:
                    logger.info("PyTorch LSTM initialized on device: %s", self.device)
            except Exception as e:
                logger.warning("Error initializing PyTorch LSTM: %s. Falling back to DiurnalCyclicalFallback.", e)
                self.pytorch_model = None
        else:
            logger.info("LSTMPredictor initialized in DiurnalCyclicalFallback mode.")

    @staticmethod
    def _normalize(values):
        return np.clip(np.asarray(values, dtype=np.float32) / 100.0, 0.0, 1.0)

    @staticmethod
    def _denormalize(value):
        return float(value) * 100.0

    def train_pipeline(self, training_data, epochs=30):
        """
        Trains the LSTM on chronological density sequences using an 80/20 train/validation split
        to prevent temporal data leakage, then evaluates validation MAE and RMSE.
        """
        if not HAS_TORCH or self.pytorch_model is None or self.force_simulation:
            return {
                "status": "success",
                "epochs": 0,
                "loss": 0.0,
                "val_mae": None,
                "val_rmse": None,
                "model": "DiurnalCyclicalFallback",
            }

        try:
            seq_length = 12
            if len(training_data) < seq_length + 10:
                return {
                    "status": "error",
                    "message": f"Insufficient data points ({len(training_data)}). Need at least {seq_length + 10} chronological observations.",
                }

            # Chronological 80/20 split BEFORE windowing to prevent train/validation leakage
            split_idx = int(len(training_data) * 0.8)
            train_series = self._normalize(training_data[:split_idx])
            val_series = self._normalize(training_data[split_idx - seq_length:])

            def build_windows(series):
                xs, ys = [], []
                for i in range(len(series) - seq_length):
                    xs.append(series[i : i + seq_length])
                    ys.append(series[i + seq_length])
                return (
                    np.array(xs, dtype=np.float32).reshape(-1, seq_length, 1),
                    np.array(ys, dtype=np.float32).reshape(-1, 1),
                )

            x_train_arr, y_train_arr = build_windows(train_series)
            x_val_arr, y_val_arr = build_windows(val_series)

            if len(x_train_arr) < 5 or len(x_val_arr) < 1:
                return {"status": "error", "message": "Insufficient windowed sequences for train/validation split."}

            x_train = torch.tensor(x_train_arr, device=self.device)
            y_train = torch.tensor(y_train_arr, device=self.device)
            x_val = torch.tensor(x_val_arr, device=self.device)
            y_val_true = y_val_arr.flatten() * 100.0

            criterion = nn.MSELoss()
            optimizer = optim.Adam(self.pytorch_model.parameters(), lr=0.01)

            self.pytorch_model.train()
            loss_val = 0.0
            for _ in range(epochs):
                optimizer.zero_grad()
                outputs = self.pytorch_model(x_train)
                loss = criterion(outputs, y_train)
                loss.backward()
                optimizer.step()
                loss_val = float(loss.item())

            # Evaluate on held-out chronological validation split
            self.pytorch_model.eval()
            with torch.no_grad():
                val_preds = self.pytorch_model(x_val).cpu().numpy().flatten() * 100.0

            errors = val_preds - y_val_true
            val_mae = float(np.mean(np.abs(errors)))
            val_rmse = float(np.sqrt(np.mean(errors ** 2)))

            # Persist trained model weights
            os.makedirs(os.path.dirname(self.weights_path), exist_ok=True)
            torch.save(self.pytorch_model.state_dict(), self.weights_path)
            logger.info("Trained PyTorchLSTM saved to %s (val_mae=%.2f, val_rmse=%.2f)", self.weights_path, val_mae, val_rmse)

            return {
                "status": "success",
                "epochs": epochs,
                "loss": round(loss_val, 5),
                "val_mae": round(val_mae, 2),
                "val_rmse": round(val_rmse, 2),
                "model": "PyTorchLSTM",
            }
        except Exception as e:
            logger.error("Error in PyTorch LSTM training: %s", e)
            return {"status": "error", "message": str(e)}

    def predict(self, recent_sequence, current_density, camera_id=1, time_horizon_mins=15):
        """
        Predicts traffic density for +15, +30, +60, or +1440 minutes.
        Uses PyTorchLSTM only when not in simulation mode and >= 12 real observations are provided.
        Otherwise uses DiurnalCyclicalFallback.
        """
        if (
            HAS_TORCH
            and self.pytorch_model is not None
            and not self.force_simulation
            and recent_sequence is not None
            and len(recent_sequence) >= 12
        ):
            try:
                self.pytorch_model.eval()
                with torch.no_grad():
                    norm_seq = self._normalize(recent_sequence[-12:]).reshape(1, 12, 1)
                    current_seq = torch.tensor(norm_seq, device=self.device)

                    steps = max(1, min(96, time_horizon_mins // 15))
                    pred_norm = float(norm_seq[0, -1, 0])

                    for _ in range(steps):
                        pred_tensor = self.pytorch_model(current_seq)
                        pred_norm = float(np.clip(pred_tensor.item(), 0.0, 1.0))

                        rolled = torch.roll(current_seq, -1, dims=1)
                        rolled[0, -1, 0] = pred_norm
                        current_seq = rolled

                    pred_val = max(5.0, min(99.5, self._denormalize(pred_norm)))
                    return self._map_to_response(pred_val, model_type="PyTorchLSTM")
            except Exception as e:
                logger.warning("LSTM inference failed: %s. Falling back to DiurnalCyclicalFallback.", e)

        # Diurnal Cyclical Mathematical Forecasting Fallback
        current_time = time.time()
        future_time = current_time + (time_horizon_mins * 60)
        future_local = time.localtime(future_time)
        future_hour = future_local.tm_hour + (future_local.tm_min / 60.0)

        # Double-Gaussian diurnal peak curve (morning ~9:00, evening ~18:30)
        peak1 = math.exp(-((future_hour - 9.0) ** 2) / (2 * (1.5 ** 2)))
        peak2 = math.exp(-((future_hour - 18.5) ** 2) / (2 * (2.0 ** 2)))
        diurnal_factor = 0.10 + 0.75 * max(peak1, peak2)

        cam_factor = 1.0
        if camera_id == 1:
            cam_factor = 1.1
        elif camera_id == 2:
            cam_factor = 1.3
        elif camera_id == 3:
            cam_factor = 0.9

        diurnal_density = diurnal_factor * 100.0 * cam_factor
        blend_factor = math.exp(-time_horizon_mins / 30.0)
        predicted_val = (float(current_density) * blend_factor) + (diurnal_density * (1.0 - blend_factor))

        # Local RNG instance avoids mutating global Python random state
        rng = random.Random(int(time.time() * 100) % 100000 + time_horizon_mins + camera_id)
        noise = (rng.random() - 0.5) * 6.0

        final_prediction = max(5.0, min(99.8, predicted_val + noise))
        return self._map_to_response(final_prediction, model_type="DiurnalCyclicalFallback")

    def _map_to_response(self, density_score, model_type="DiurnalCyclicalFallback"):
        if density_score < 30.0:
            level = "low"
        elif density_score < 60.0:
            level = "medium"
        elif density_score < 80.0:
            level = "high"
        else:
            level = "critical"

        return {
            "predicted_density": round(density_score, 2),
            "predicted_congestion_level": level,
            "model_type": model_type,
        }
