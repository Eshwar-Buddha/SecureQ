"""
QuantumShield-ML Dataset Loader
Loads and parses NSL-KDD dataset.
"""
import os
import numpy as np
import pandas as pd
from typing import Tuple
from sklearn.model_selection import train_test_split

from core.config import KDD_TRAIN_FILE, KDD_TEST_FILE, KDD_COLUMNS, DATA_SPLIT_MODE
from core.logger import get_logger

logger = get_logger("DatasetLoader")


def load_kdd_data(filepath: str = None,
                  max_samples: int = None) -> pd.DataFrame:
    """
    Load NSL-KDD dataset from txt file.
    Format: CSV without headers, 41 features + label + difficulty
    """
    filepath = filepath or KDD_TRAIN_FILE

    if not os.path.exists(filepath):
        logger.warning(f"Dataset not found: {filepath}")
        logger.info("Using synthetic data as fallback")
        from data.synthetic_generator import generate_synthetic_data
        return generate_synthetic_data(max_samples or 1000)

    logger.info(f"Loading dataset from {filepath}")
    df = pd.read_csv(filepath, header=None, names=KDD_COLUMNS)

    if max_samples and len(df) > max_samples:
        # Preserve label distribution when sub-sampling.
        tmp = df.copy()
        tmp['binary_label'] = (tmp['label'] != 'normal').astype(int)
        sampled_parts = []
        for _, grp in tmp.groupby('binary_label', group_keys=False):
            n_take = max(1, int(max_samples * len(grp) / len(tmp)))
            sampled_parts.append(grp.sample(n=n_take, random_state=42))
        sampled = pd.concat(sampled_parts)
        if len(sampled) < max_samples:
            remain = tmp.drop(sampled.index)
            sampled = pd.concat(
                [sampled, remain.sample(n=max_samples - len(sampled), random_state=42)]
            )
        df = sampled.head(max_samples).reset_index(drop=True)

    # Binary labels: normal=0, attack=1
    df['binary_label'] = (df['label'] != 'normal').astype(int)

    logger.info(
        f"Loaded {len(df)} samples | "
        f"Normal: {(df['binary_label'] == 0).sum()} | "
        f"Attack: {(df['binary_label'] == 1).sum()}"
    )
    return df


def prepare_train_test(
    train_samples: int = 500,
    test_samples: int = 200
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Load and split data into train/test sets.
    Returns: X_train, X_test, y_train, y_test (raw, before processing).
    """
    from data.feature_processor import FeatureProcessor

    if DATA_SPLIT_MODE == "random_split":
        total = train_samples + test_samples
        full_df = load_kdd_data(KDD_TRAIN_FILE, max_samples=total)
        train_df, test_df = train_test_split(
            full_df,
            test_size=test_samples / total,
            random_state=42,
            stratify=full_df["binary_label"],
        )
        train_df = train_df.reset_index(drop=True)
        test_df = test_df.reset_index(drop=True)
    else:
        train_df = load_kdd_data(KDD_TRAIN_FILE, max_samples=train_samples)
        test_df = load_kdd_data(KDD_TEST_FILE, max_samples=test_samples)

    processor = FeatureProcessor()

    X_train = processor.fit_transform(train_df)
    y_train = train_df['binary_label'].values

    X_test = processor.transform(test_df)
    y_test = test_df['binary_label'].values

    logger.info(
        f"Prepared data | Train: {X_train.shape} | Test: {X_test.shape}"
    )
    return X_train, X_test, y_train, y_test, processor


def prepare_hybrid_train_test(
    train_samples: int = 500,
    test_samples: int = 200
):
    """
    Prepare both quantum-reduced and full classical feature matrices.
    """
    from data.feature_processor import FeatureProcessor, build_classical_features

    if DATA_SPLIT_MODE == "random_split":
        total = train_samples + test_samples
        full_df = load_kdd_data(KDD_TRAIN_FILE, max_samples=total)
        train_df, test_df = train_test_split(
            full_df,
            test_size=test_samples / total,
            random_state=42,
            stratify=full_df["binary_label"],
        )
        train_df = train_df.reset_index(drop=True)
        test_df = test_df.reset_index(drop=True)
    else:
        train_df = load_kdd_data(KDD_TRAIN_FILE, max_samples=train_samples)
        test_df = load_kdd_data(KDD_TEST_FILE, max_samples=test_samples)

    processor = FeatureProcessor()
    Xq_train = processor.fit_transform(train_df)
    Xq_test = processor.transform(test_df)
    y_train = train_df['binary_label'].values
    y_test = test_df['binary_label'].values
    Xc_train, Xc_test, _, _ = build_classical_features(train_df, test_df)

    logger.info(
        f"Prepared hybrid data | Q-train: {Xq_train.shape} | Q-test: {Xq_test.shape} | "
        f"C-train: {Xc_train.shape} | C-test: {Xc_test.shape}"
    )
    return Xq_train, Xq_test, Xc_train, Xc_test, y_train, y_test, processor
