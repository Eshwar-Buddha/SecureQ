"""Evidence metrics from alert history."""
from core.evidence import build_evidence_from_history


def test_evidence_confusion_and_threshold_curve():
    history = []
    for _ in range(30):
        history.append({
            "true_label": 0,
            "prediction": 0,
            "confidence": 0.2,
        })
    for _ in range(30):
        history.append({
            "true_label": 1,
            "prediction": 1,
            "confidence": 0.85,
        })
    ev = build_evidence_from_history(history)
    assert ev["accuracy"] == 1.0
    assert ev["confusion"]["tp"] == 30
    assert ev["confusion"]["tn"] == 30
    assert len(ev["threshold_curve"]) > 0
