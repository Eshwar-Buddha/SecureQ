"""
QuantumShield-ML Feature Processor
Normalizes, encodes, and reduces dimensionality of KDD features for VQC.
"""
import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from sklearn.feature_selection import SelectKBest, mutual_info_classif

from core.config import N_QUBITS, CATEGORICAL_FEATURES
from core.logger import get_logger

logger = get_logger("FeatureProcessor")


class FeatureProcessor:
    """
    Pipeline:
    categorical one-hot -> min-max normalize -> mutual information top-k
    -> angle encode [0, pi] with train-fitted angle scaler.
    """

    def __init__(self, n_components: int = N_QUBITS):
        self.n_components = n_components
        self.scaler = MinMaxScaler()
        self.selector = SelectKBest(score_func=mutual_info_classif, k=n_components)
        self._feature_columns = []
        self._selected_columns = []
        self._angle_min = None
        self._angle_range = None
        self._fitted = False

    def fit_transform(self, df: pd.DataFrame) -> np.ndarray:
        """Fit on training data and transform."""
        df_processed = self._encode_categoricals(df, fit=True)
        numerical = self._get_numerical(df_processed)
        labels = df['binary_label'].values.astype(int)

        # Scale to [0, 1]
        scaled = self.scaler.fit_transform(numerical)

        # Select top-k informative features
        reduced = self.selector.fit_transform(scaled, labels)
        feature_names = [c for c in df_processed.columns if c not in ['label', 'binary_label', 'difficulty']]
        selected_mask = self.selector.get_support()
        self._selected_columns = [name for name, keep in zip(feature_names, selected_mask) if keep]

        # Fit angle scaler on training reduced features only.
        self._fit_angle_scaler(reduced)
        angles = self._angle_encode(reduced)

        self._fitted = True
        logger.info(
            f"Fitted processor | "
            f"Input features: {numerical.shape[1]} → "
            f"Selected features: {self.n_components}"
        )
        logger.info(f"Top features: {', '.join(self._selected_columns)}")
        return angles

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        """Transform data using fitted processor."""
        if not self._fitted:
            raise RuntimeError("FeatureProcessor not fitted yet")

        df_processed = self._encode_categoricals(df, fit=False)
        numerical = self._get_numerical(df_processed)

        scaled = self.scaler.transform(numerical)
        reduced = self.selector.transform(scaled)
        angles = self._angle_encode(reduced)
        return angles

    def transform_single(self, sample: dict) -> np.ndarray:
        """Transform a single sample dict for inference."""
        df = pd.DataFrame([sample])
        return self.transform(df)[0]

    def _encode_categoricals(self, df: pd.DataFrame,
                             fit: bool = False) -> pd.DataFrame:
        """One-hot encode categorical features with fixed train columns."""
        df = df.copy()
        present = [c for c in CATEGORICAL_FEATURES if c in df.columns]
        df_encoded = pd.get_dummies(df, columns=present, dtype=float)
        if fit:
            self._feature_columns = list(df_encoded.columns)
            return df_encoded

        # Align to training columns and handle unseen categories by dropping extras.
        for col in self._feature_columns:
            if col not in df_encoded.columns:
                df_encoded[col] = 0.0
        df_encoded = df_encoded[[c for c in self._feature_columns if c in df_encoded.columns]]
        return df_encoded

    def _get_numerical(self, df: pd.DataFrame) -> np.ndarray:
        """Extract numerical features only."""
        exclude = ['label', 'binary_label', 'difficulty']
        feature_cols = [c for c in df.columns if c not in exclude]
        return df[feature_cols].values.astype(np.float64)

    def _angle_encode(self, data: np.ndarray) -> np.ndarray:
        """Map features to [0, π] for RY gate encoding."""
        if self._angle_min is None or self._angle_range is None:
            raise RuntimeError("Angle scaler not fitted")
        normalized = (data - self._angle_min) / self._angle_range
        normalized = np.clip(normalized, 0.0, 1.0)
        return normalized * np.pi

    def _fit_angle_scaler(self, data: np.ndarray):
        """Fit min/max stats for angle encoding on train set only."""
        mins = data.min(axis=0)
        maxs = data.max(axis=0)
        ranges = maxs - mins
        ranges[ranges == 0] = 1.0
        self._angle_min = mins
        self._angle_range = ranges


def build_classical_features(train_df: pd.DataFrame, test_df: pd.DataFrame):
    """
    Build full-dimensional classical features (no qubit reduction).
    Returns scaled matrices suitable for classical models.
    """
    train = train_df.copy()
    test = test_df.copy()

    drop_cols = ["label", "difficulty", "binary_label"]
    y_train = train["binary_label"].values.astype(int)
    y_test = test["binary_label"].values.astype(int)

    x_train_raw = train.drop(columns=[c for c in drop_cols if c in train.columns])
    x_test_raw = test.drop(columns=[c for c in drop_cols if c in test.columns])

    x_train_encoded = pd.get_dummies(
        x_train_raw, columns=[c for c in CATEGORICAL_FEATURES if c in x_train_raw.columns], dtype=float
    )
    x_test_encoded = pd.get_dummies(
        x_test_raw, columns=[c for c in CATEGORICAL_FEATURES if c in x_test_raw.columns], dtype=float
    )

    x_test_encoded = x_test_encoded.reindex(columns=x_train_encoded.columns, fill_value=0.0)

    scaler = MinMaxScaler()
    x_train = scaler.fit_transform(x_train_encoded.values.astype(np.float64))
    x_test = scaler.transform(x_test_encoded.values.astype(np.float64))
    return x_train, x_test, y_train, y_test
