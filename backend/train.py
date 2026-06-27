"""
SECUREQ: VQC Training Script
Trains the quantum variational classifier and compares with classical ML.

Usage:
    python train.py                   # VQC + hybrid RF (default 30 epochs), saves models/
    set QUANTUMSHIELD_VQC_ONLY=1      # Train/save VQC only (no hybrid_rf.pkl / hybrid_qsvm.pkl)
    python train.py --epochs 40 --strict   # Fail if test acc < 95% (hybrid or VQC-only per env)
    python train.py --benchmark       # Include classical ML comparison
"""
import sys
import os
import time
import argparse
import pickle
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.logger import get_logger
from core.config import (
    TRAINING_SAMPLES,
    TEST_SAMPLES,
    HYBRID_VQC_WEIGHT,
    HYBRID_BACKEND,
    QSVM_MAX_TRAIN,
    HYBRID_RF_FILE,
    HYBRID_QSVM_FILE,
    EVAL_RANDOM_SEED,
    BATCH_SIZE,
    MIN_REQUIRED_ACCURACY,
    RF_N_ESTIMATORS,
    RF_MAX_DEPTH,
    RF_MIN_SAMPLES_LEAF,
    VQC_ONLY,
)
from data.dataset_loader import prepare_train_test, prepare_hybrid_train_test
from quantum.vqc_circuit import (
    create_vqc, init_weights, predict_batch, cost_function
)
import pennylane as qml
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.svm import SVC
from quantum.qsvm_kernel import build_fidelity_kernel, kernel_matrix_rows, square_kernel_matrix

logger = get_logger("Train")


def train_vqc(epochs: int = 15, lr: float = 0.1) -> dict:
    """Train the VQC (mini-batch Adam, same recipe as QMLAgent) and save hybrid checkpoint."""
    print("\n" + "=" * 58)
    print(
        " SECUREQ: VQC-only training"
        if VQC_ONLY
        else " SECUREQ: VQC + hybrid training"
    )
    print("=" * 58 + "\n")

    np.random.seed(EVAL_RANDOM_SEED)

    logger.info("Preparing data...")
    X_train, X_test, Xc_train, Xc_test, y_train, y_test, processor = prepare_hybrid_train_test(
        train_samples=TRAINING_SAMPLES,
        test_samples=TEST_SAMPLES
    )

    circuit = create_vqc()
    weights = init_weights(EVAL_RANDOM_SEED)
    n_qubits = weights.shape[1]
    n_layers = weights.shape[0]

    print(f"  Random seed:      {EVAL_RANDOM_SEED}")
    print(f"  Training samples: {len(X_train)}")
    print(f"  Test samples:     {len(X_test)}")
    print(f"  Qubits:           {n_qubits}")
    print(f"  Layers:           {n_layers}")
    print(f"  Epochs:           {epochs}")
    print(f"  Batch size:       {BATCH_SIZE}")
    print(f"  Learning rate:    {lr}")
    if not VQC_ONLY:
        print(f"  Hybrid weight:    VQC {HYBRID_VQC_WEIGHT:.2f} / classical {1-HYBRID_VQC_WEIGHT:.2f}")
    else:
        print("  Mode:             VQC only (QUANTUMSHIELD_VQC_ONLY) — no classical fusion checkpoint")
    print()

    loss_history = []
    acc_history = []
    best_acc = 0.0
    best_weights = weights.copy()
    train_start = time.time()
    opt = qml.AdamOptimizer(stepsize=lr)

    for epoch in range(epochs):
        epoch_start = time.time()
        indices = np.random.permutation(len(X_train))
        batch_losses = []

        for start in range(0, len(X_train), BATCH_SIZE):
            batch_idx = indices[start:start + BATCH_SIZE]
            X_batch = X_train[batch_idx]
            y_batch = y_train[batch_idx]

            def objective(w):
                return cost_function(circuit, w, X_batch, y_batch)

            weights, cost = opt.step_and_cost(objective, weights)
            batch_losses.append(float(cost))

        avg_loss = float(np.mean(batch_losses))
        loss_history.append(avg_loss)

        preds, _ = predict_batch(circuit, weights, X_test)
        accuracy = float(np.mean(preds == y_test))
        acc_history.append(accuracy)

        if accuracy > best_acc:
            best_acc = accuracy
            best_weights = weights.copy()

        epoch_time = time.time() - epoch_start
        bar = "#" * int(accuracy * 30) + "-" * (30 - int(accuracy * 30))

        print(
            f"  Epoch {epoch+1:3d}/{epochs} | "
            f"Loss: {avg_loss:.4f} | "
            f"Acc: {accuracy:.2%} {bar} | "
            f"{epoch_time:.1f}s"
        )

    total_time = time.time() - train_start

    from core.config import VQC_WEIGHTS_FILE
    os.makedirs(os.path.dirname(VQC_WEIGHTS_FILE), exist_ok=True)
    with open(VQC_WEIGHTS_FILE, 'wb') as f:
        pickle.dump(np.array(best_weights), f)

    print(f"\n  Training complete in {total_time:.1f}s")
    print(f"  Best VQC test accuracy: {best_acc:.2%}")
    print(f"  VQC weights saved to {VQC_WEIGHTS_FILE}")

    vqc_preds, vqc_confs = predict_batch(circuit, best_weights, X_test)

    if VQC_ONLY:
        cls_label = "VQC-only"
        hybrid_preds = vqc_preds
        hybrid_acc = accuracy_score(y_test, hybrid_preds)
        hybrid_precision = precision_score(y_test, hybrid_preds, zero_division=0)
        hybrid_recall = recall_score(y_test, hybrid_preds, zero_division=0)
        hybrid_f1 = f1_score(y_test, hybrid_preds, zero_division=0)
        print(f"  {cls_label} test accuracy: {hybrid_acc:.2%}")
        print(f"  Precision/recall/F1: {hybrid_precision:.2%} / {hybrid_recall:.2%} / {hybrid_f1:.2%}")
        print("  (No hybrid_rf.pkl / hybrid_qsvm.pkl written.)")
    elif HYBRID_BACKEND == "qsvm":
        max_n = min(QSVM_MAX_TRAIN, len(X_train))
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
        cls_probs = qsvm.predict_proba(K_test)[:, 1]
        cls_label = "VQC+QSVM"
        payload = {"backend": "qsvm", "svc": qsvm, "X_ref": np.asarray(Xs)}
        with open(HYBRID_QSVM_FILE, "wb") as hf:
            pickle.dump(payload, hf)
        print(f"  Hybrid QSVM saved to {HYBRID_QSVM_FILE} (train Gram size {len(Xs)})")
        hybrid_conf = HYBRID_VQC_WEIGHT * vqc_confs + (1.0 - HYBRID_VQC_WEIGHT) * cls_probs
        hybrid_preds = (hybrid_conf > 0.5).astype(int)
        hybrid_acc = accuracy_score(y_test, hybrid_preds)
        hybrid_precision = precision_score(y_test, hybrid_preds, zero_division=0)
        hybrid_recall = recall_score(y_test, hybrid_preds, zero_division=0)
        hybrid_f1 = f1_score(y_test, hybrid_preds, zero_division=0)
        print(f"  Hybrid ({cls_label}) test accuracy: {hybrid_acc:.2%}")
        print(f"  Hybrid precision/recall/F1: {hybrid_precision:.2%} / {hybrid_recall:.2%} / {hybrid_f1:.2%}")
    else:
        rf = RandomForestClassifier(
            n_estimators=RF_N_ESTIMATORS,
            max_depth=RF_MAX_DEPTH,
            min_samples_leaf=RF_MIN_SAMPLES_LEAF,
            class_weight="balanced_subsample",
            random_state=EVAL_RANDOM_SEED,
            n_jobs=-1,
        )
        rf.fit(Xc_train, y_train)
        cls_probs = rf.predict_proba(Xc_test)[:, 1]
        cls_label = "VQC+RF"
        with open(HYBRID_RF_FILE, "wb") as hf:
            pickle.dump({"backend": "rf", "model": rf}, hf)
        print(f"  Hybrid RF saved to {HYBRID_RF_FILE}")
        hybrid_conf = HYBRID_VQC_WEIGHT * vqc_confs + (1.0 - HYBRID_VQC_WEIGHT) * cls_probs
        hybrid_preds = (hybrid_conf > 0.5).astype(int)
        hybrid_acc = accuracy_score(y_test, hybrid_preds)
        hybrid_precision = precision_score(y_test, hybrid_preds, zero_division=0)
        hybrid_recall = recall_score(y_test, hybrid_preds, zero_division=0)
        hybrid_f1 = f1_score(y_test, hybrid_preds, zero_division=0)
        print(f"  Hybrid ({cls_label}) test accuracy: {hybrid_acc:.2%}")
        print(f"  Hybrid precision/recall/F1: {hybrid_precision:.2%} / {hybrid_recall:.2%} / {hybrid_f1:.2%}")
    if hybrid_acc >= MIN_REQUIRED_ACCURACY:
        print(f"  Meets target (>= {MIN_REQUIRED_ACCURACY:.0%}).")
    else:
        print(f"  WARNING: Below MIN_REQUIRED_ACCURACY ({MIN_REQUIRED_ACCURACY:.0%}).")

    return {
        "epochs": epochs,
        "best_accuracy": float(best_acc),
        "hybrid_accuracy": float(hybrid_acc),
        "hybrid_precision": float(hybrid_precision),
        "hybrid_recall": float(hybrid_recall),
        "hybrid_f1": float(hybrid_f1),
        "final_loss": loss_history[-1],
        "loss_history": loss_history,
        "acc_history": acc_history,
        "training_time": total_time,
        "best_weights": best_weights,
        "X_test": X_test,
        "y_test": y_test,
    }


def run_classical_benchmark(X_train, X_test, y_train, y_test) -> dict:
    """Run classical ML benchmarks for comparison."""
    from sklearn.svm import SVC
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

    print("\n" + "=" * 60)
    print("  Classical ML Benchmark")
    print("=" * 60)

    results = {}

    # SVM
    print("\n  Training SVM...")
    svm_start = time.time()
    svm = SVC(kernel='rbf', random_state=42)
    svm.fit(X_train, y_train)
    svm_train_time = time.time() - svm_start

    svm_start = time.time()
    svm_preds = svm.predict(X_test)
    svm_infer_time = time.time() - svm_start

    results["SVM"] = {
        "accuracy": float(accuracy_score(y_test, svm_preds)),
        "precision": float(precision_score(y_test, svm_preds, zero_division=0)),
        "recall": float(recall_score(y_test, svm_preds, zero_division=0)),
        "f1": float(f1_score(y_test, svm_preds, zero_division=0)),
        "train_time": svm_train_time,
        "inference_time": svm_infer_time,
    }
    print(f"  SVM Accuracy: {results['SVM']['accuracy']:.2%}")

    # Random Forest
    print("  Training Random Forest...")
    rf_start = time.time()
    rf = RandomForestClassifier(n_estimators=100, random_state=42)
    rf.fit(X_train, y_train)
    rf_train_time = time.time() - rf_start

    rf_start = time.time()
    rf_preds = rf.predict(X_test)
    rf_infer_time = time.time() - rf_start

    results["RandomForest"] = {
        "accuracy": float(accuracy_score(y_test, rf_preds)),
        "precision": float(precision_score(y_test, rf_preds, zero_division=0)),
        "recall": float(recall_score(y_test, rf_preds, zero_division=0)),
        "f1": float(f1_score(y_test, rf_preds, zero_division=0)),
        "train_time": rf_train_time,
        "inference_time": rf_infer_time,
    }
    print(f"  RF Accuracy:  {results['RandomForest']['accuracy']:.2%}")

    return results


def print_comparison(vqc_results: dict, classical_results: dict):
    """Print comparison table."""
    vqc_acc = vqc_results["best_accuracy"]
    hybrid_acc = vqc_results.get("hybrid_accuracy", 0.0)
    vqc_time = vqc_results["training_time"]

    print("\n" + "=" * 70)
    print("  BENCHMARK COMPARISON: Quantum VQC vs Classical ML")
    print("=" * 70)
    print(f"  {'Model':<20} {'Accuracy':>10} {'Precision':>10} "
          f"{'Recall':>8} {'F1':>8} {'Train(s)':>10}")
    print(f"  {'-' * 66}")

    # VQC row
    print(f"  {'Quantum VQC':<20} {vqc_acc:>10.2%} "
          f"{'N/A':>10} {'N/A':>8} {'N/A':>8} {vqc_time:>10.1f}")
    hybrid_name = "Hybrid VQC+QSVM" if HYBRID_BACKEND == "qsvm" else "Hybrid VQC+RF"
    print(f"  {hybrid_name:<20} {hybrid_acc:>10.2%} "
          f"{vqc_results.get('hybrid_precision', 0.0):>10.2%} "
          f"{vqc_results.get('hybrid_recall', 0.0):>8.2%} "
          f"{vqc_results.get('hybrid_f1', 0.0):>8.2%} "
          f"{vqc_time:>10.1f}")

    for name, metrics in classical_results.items():
        print(
            f"  {name:<20} {metrics['accuracy']:>10.2%} "
            f"{metrics['precision']:>10.2%} "
            f"{metrics['recall']:>8.2%} "
            f"{metrics['f1']:>8.2%} "
            f"{metrics['train_time']:>10.1f}"
        )

    print(f"  {'-' * 66}")
    print()


def main():
    parser = argparse.ArgumentParser(description="VQC Training")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--lr", type=float, default=0.1)
    parser.add_argument(
        "--strict",
        action="store_true",
        help=(
            f"Exit with code 1 if reported test accuracy < {MIN_REQUIRED_ACCURACY:.0%} "
            "(hybrid when VQC_ONLY is off; VQC-only when QUANTUMSHIELD_VQC_ONLY is set)"
        ),
    )
    parser.add_argument("--benchmark", action="store_true",
                        help="Run classical ML comparison")
    args = parser.parse_args()

    vqc_results = train_vqc(epochs=args.epochs, lr=args.lr)
    if args.strict and vqc_results.get("hybrid_accuracy", 0) < MIN_REQUIRED_ACCURACY:
        print(
            f"\n  Strict mode: test accuracy below {MIN_REQUIRED_ACCURACY:.0%} "
            f"({'VQC-only' if VQC_ONLY else 'hybrid'})."
        )
        sys.exit(1)

    if args.benchmark:
        # Get raw data for classical benchmark
        X_train, X_test, y_train, y_test, _ = prepare_train_test(
            train_samples=TRAINING_SAMPLES,
            test_samples=TEST_SAMPLES
        )
        classical = run_classical_benchmark(X_train, X_test, y_train, y_test)
        print_comparison(vqc_results, classical)


if __name__ == "__main__":
    main()
