"""
Rubric-style evaluation metrics from live alert history (binary classification).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _binary_arrays(history: List[Dict[str, Any]]) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    ys = []
    ps = []
    for row in history:
        tl = row.get("true_label")
        pr = row.get("prediction")
        if tl is None or pr is None or int(tl) < 0 or int(pr) < 0:
            continue
        ys.append(int(tl))
        ps.append(int(pr))
    if len(ys) < 2:
        return None
    return np.array(ys, dtype=int), np.array(ps, dtype=int)


def confusion_counts(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    return {"tn": tn, "fp": fp, "fn": fn, "tp": tp, "matrix": [[tn, fp], [fn, tp]]}


def precision_recall_f1(tp: int, fp: int, fn: int) -> Dict[str, float]:
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return {"precision": prec, "recall": rec, "f1": f1}


def build_evidence_from_history(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "sample_count": len(history),
        "confusion": None,
        "accuracy": None,
        "per_class": {},
        "false_positive_rate": None,
        "threshold_curve": [],
    }
    arr = _binary_arrays(history)
    if arr is None:
        return out
    y_true, y_pred = arr
    acc = float(np.mean(y_true == y_pred))
    cc = confusion_counts(y_true, y_pred)
    out["confusion"] = cc
    out["accuracy"] = acc
    neg = precision_recall_f1(cc["tn"], cc["fn"], cc["fp"])
    pos = precision_recall_f1(cc["tp"], cc["fp"], cc["fn"])
    out["per_class"] = {
        "normal_0": {**neg, "support": int(np.sum(y_true == 0))},
        "attack_1": {**pos, "support": int(np.sum(y_true == 1))},
    }
    fp_denom = int(np.sum(y_true == 0))
    out["false_positive_rate"] = (cc["fp"] / fp_denom) if fp_denom else 0.0

    scores = []
    labels = []
    for row in history:
        tl = row.get("true_label")
        if tl is None or int(tl) < 0:
            continue
        c = row.get("confidence")
        if c is None:
            continue
        scores.append(float(c))
        labels.append(int(tl))
    scores = np.array(scores, dtype=np.float64)
    labels = np.array(labels, dtype=int)
    if len(scores) >= 5:
        thresholds = np.linspace(0.02, 0.98, 24)
        curve = []
        for t in thresholds:
            pred = (scores >= t).astype(int)
            tp = int(np.sum((labels == 1) & (pred == 1)))
            fp = int(np.sum((labels == 0) & (pred == 1)))
            fn = int(np.sum((labels == 1) & (pred == 0)))
            tn = int(np.sum((labels == 0) & (pred == 0)))
            tpr = tp / (tp + fn) if (tp + fn) else 0.0
            prec = tp / (tp + fp) if (tp + fp) else 0.0
            curve.append({
                "threshold": float(t),
                "tpr": tpr,
                "precision": prec,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "tp": tp,
            })
        out["threshold_curve"] = curve
    return out
