#!/usr/bin/env python3
"""
Reproducible evaluation pack: metrics JSON + optional confusion-matrix PNG.
Uses fixed seed from core.config.EVAL_RANDOM_SEED and dataset split random_state=42.

Usage:
  python scripts/run_evaluation.py --output exports/eval
  python scripts/run_evaluation.py --epochs 8 --output exports/eval
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

# backend/scripts/ → repository root (exports/, dataset/, models/)
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.config import (  # noqa: E402
    EVAL_RANDOM_SEED,
    HYBRID_VQC_WEIGHT,
    TRAINING_SAMPLES,
    TEST_SAMPLES,
    BATCH_SIZE,
    LEARNING_RATE,
)
from data.dataset_loader import prepare_hybrid_train_test  # noqa: E402
from quantum.vqc_circuit import (  # noqa: E402
    create_vqc,
    init_weights,
    predict_batch,
    cost_function,
)
from quantum.qsvm_kernel import build_fidelity_kernel, kernel_matrix_rows, square_kernel_matrix  # noqa: E402
import pennylane as qml  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score  # noqa: E402
from sklearn.svm import SVC  # noqa: E402


def _metrics(y_true, y_pred) -> dict:
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_macro": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "false_positive_rate": float(
            np.sum((np.asarray(y_true) == 0) & (np.asarray(y_pred) == 1))
            / max(1, int(np.sum(np.asarray(y_true) == 0)))
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=os.path.join(ROOT, "exports", "eval"))
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--qsvm-train", type=int, default=120)
    args = parser.parse_args()

    np.random.seed(EVAL_RANDOM_SEED)
    os.makedirs(args.output, exist_ok=True)

    t0 = time.time()
    X_train, X_test, Xc_train, Xc_test, y_train, y_test, _processor = prepare_hybrid_train_test(
        train_samples=TRAINING_SAMPLES,
        test_samples=TEST_SAMPLES,
    )
    circuit = create_vqc()
    weights = init_weights(seed=EVAL_RANDOM_SEED)
    opt = qml.AdamOptimizer(stepsize=LEARNING_RATE)

    for epoch in range(args.epochs):
        indices = np.random.permutation(len(X_train))
        for start in range(0, len(X_train), BATCH_SIZE):
            batch_idx = indices[start : start + BATCH_SIZE]
            X_batch = X_train[batch_idx]
            y_batch = y_train[batch_idx]

            def objective(w):
                return cost_function(circuit, w, X_batch, y_batch)

            weights, _ = opt.step_and_cost(objective, weights)

    vqc_pred, vqc_conf = predict_batch(circuit, weights, X_test)
    vqc_metrics = _metrics(y_test, vqc_pred)

    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=16,
        random_state=EVAL_RANDOM_SEED,
        class_weight="balanced_subsample",
        n_jobs=-1,
    )
    rf.fit(Xc_train, y_train)
    rf_proba = rf.predict_proba(Xc_test)[:, 1]
    hybrid_rf_conf = HYBRID_VQC_WEIGHT * vqc_conf + (1.0 - HYBRID_VQC_WEIGHT) * rf_proba
    hybrid_rf_pred = (hybrid_rf_conf > 0.5).astype(int)
    hybrid_rf_metrics = _metrics(y_test, hybrid_rf_pred)

    max_n = min(args.qsvm_train, len(X_train))
    if len(X_train) > max_n:
        Xs, _, ys, _ = train_test_split(
            X_train, y_train, train_size=max_n, stratify=y_train, random_state=EVAL_RANDOM_SEED
        )
    else:
        Xs, ys = X_train, y_train
    kernel = build_fidelity_kernel()
    K_train = square_kernel_matrix(Xs, kernel)
    K_train += np.eye(len(K_train)) * 1e-6
    qsvm = SVC(kernel="precomputed", probability=True, class_weight="balanced")
    qsvm.fit(K_train, ys)
    K_test = kernel_matrix_rows(Xs, X_test, kernel)
    qsvm_proba = qsvm.predict_proba(K_test)[:, 1]
    hybrid_qsvm_conf = HYBRID_VQC_WEIGHT * vqc_conf + (1.0 - HYBRID_VQC_WEIGHT) * qsvm_proba
    hybrid_qsvm_pred = (hybrid_qsvm_conf > 0.5).astype(int)
    hybrid_qsvm_metrics = _metrics(y_test, hybrid_qsvm_pred)

    results = {
        "meta": {
            "seed": EVAL_RANDOM_SEED,
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "vqc_epochs": args.epochs,
            "hybrid_vqc_weight": HYBRID_VQC_WEIGHT,
            "qsvm_gram_train_size": int(len(Xs)),
            "seconds": round(time.time() - t0, 3),
            "data_split": "prepare_hybrid_train_test(random_state=42 stratify)",
        },
        "vqc_only": vqc_metrics,
        "hybrid_random_forest": hybrid_rf_metrics,
        "hybrid_qsvm": hybrid_qsvm_metrics,
    }

    out_json = os.path.join(args.output, "results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("Wrote", out_json)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(1, 2, figsize=(8, 3.2))
        tn, fp, fn, tp = (
            np.sum((y_test == 0) & (hybrid_rf_pred == 0)),
            np.sum((y_test == 0) & (hybrid_rf_pred == 1)),
            np.sum((y_test == 1) & (hybrid_rf_pred == 0)),
            np.sum((y_test == 1) & (hybrid_rf_pred == 1)),
        )
        ax[0].imshow([[tn, fp], [fn, tp]], cmap="Blues")
        ax[0].set_xticks([0, 1])
        ax[0].set_yticks([0, 1])
        ax[0].set_xticklabels(["Pred 0", "Pred 1"])
        ax[0].set_yticklabels(["True 0", "True 1"])
        for (j, i), label in np.ndenumerate(np.array([[tn, fp], [fn, tp]])):
            ax[0].text(i, j, int(label), ha="center", va="center", color="black")
        ax[0].set_title("Hybrid RF confusion")

        thresholds = np.linspace(0.05, 0.95, 20)
        tpr_list = []
        prec_list = []
        for t in thresholds:
            p = (hybrid_rf_conf >= t).astype(int)
            tp_ = np.sum((y_test == 1) & (p == 1))
            fn_ = np.sum((y_test == 1) & (p == 0))
            fp_ = np.sum((y_test == 0) & (p == 1))
            tpr_list.append(tp_ / (tp_ + fn_) if (tp_ + fn_) else 0.0)
            prec_list.append(tp_ / (tp_ + fp_) if (tp_ + fp_) else 0.0)
        ax[1].plot(thresholds, tpr_list, label="TPR (recall attack)")
        ax[1].plot(thresholds, prec_list, label="Precision (attack)")
        ax[1].set_xlabel("Threshold on hybrid score")
        ax[1].legend(fontsize=8)
        ax[1].set_title("RF hybrid threshold tradeoff")
        fig.tight_layout()
        png_path = os.path.join(args.output, "charts.png")
        fig.savefig(png_path, dpi=120)
        plt.close(fig)
        print("Wrote", png_path)
    except Exception as exc:
        print("matplotlib chart skip:", exc)


if __name__ == "__main__":
    main()
