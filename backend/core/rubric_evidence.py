"""
Maps hackathon rubric criteria to live, quantified evidence from the running app.
Judges assign scores; this payload documents what the application demonstrates.
"""
from __future__ import annotations

from typing import Any, Dict, List

from core.config import N_LAYERS, N_QUBITS, EVAL_RANDOM_SEED
from core.evidence import build_evidence_from_history


def build_rubric_scorecard(orch: Any) -> Dict[str, Any]:
    monitor = orch.monitor
    alert_history = list(monitor.alert_history)
    evidence = build_evidence_from_history(alert_history)
    traces = orch.get_cycle_traces()
    n_traces = len(traces)
    total_cycles = monitor.total_cycles
    hybrid = getattr(orch.qml, "_hybrid_backend", "rf")
    vqc_only = bool(getattr(orch.qml, "_vqc_only", False))
    qml_m = orch.qml.get_metrics()
    pqc_m = orch.pqc.get_metrics()
    strict_on = bool(orch.get_status().get("strict_demo_mode"))

    esc_non_safe = sum(
        1 for a in alert_history
        if (a.get("alert_level") or "SAFE") != "SAFE"
    )
    esc_pct = (esc_non_safe / max(1, len(alert_history))) * 100 if alert_history else 0.0

    acc = evidence.get("accuracy")
    confusion = evidence.get("confusion")
    has_validation = confusion is not None and acc is not None

    idea: Dict[str, Any] = {
        "id": "idea_clarity",
        "title": "Idea Clarity & Relevance",
        "max_points": 10,
        "one_liner": "Net-work threat telemetry triage with policy-driven quantum-secure escalation.",
        "evidence": [
            "Problem: classify benign vs attack traffic (NSL-KDD) and respond with the right security path.",
            "Outcome: SAFE cycles stay on detect-plus-monitor; threats trigger PQC + QSDC + verification.",
            f"Session cycles completed: {total_cycles}",
        ],
        "show_here": ["Overview (path + breakdown)", "Setup (scenario selection)"],
    }

    unique: Dict[str, Any] = {
        "id": "uniqueness",
        "title": "Uniqueness & Usefulness",
        "max_points": 10,
        "one_liner": "Multi-agent orchestration with selective quantum escalation—not always-on crypto.",
        "evidence": [
            f"Adaptive escalation observed in {esc_pct:.1f}% of recorded alerts (non-SAFE share).",
            (
                "QML inference: VQC-only (env QUANTUMSHIELD_VQC_ONLY) — pure variational classifier path, no fusion."
                if vqc_only
                else (
                    "Hybrid detector: VQC fused with "
                    + ("quantum-kernel QSVM" if hybrid == "qsvm" else "RandomForest")
                    + " on classical features."
                )
            ),
            "Demo scenarios: normal / tamper / failure for controlled judging.",
        ],
        "show_here": ["Overview", "Modes", "Analytics (SAFE vs THREAT comparison)"],
    }

    quantum: Dict[str, Any] = {
        "id": "quantum_usage",
        "title": "Basic Quantum Usage",
        "max_points": 10,
        "one_liner": "Three quantum-technology tracks in one product: QML, PQC, QSDC simulation.",
        "evidence": [
            f"QML: PennyLane VQC with {N_QUBITS} qubits, {N_LAYERS} entangling layers, multi-qubit readout.",
            f"PQC: Kyber-class KEM + AES-256-GCM (real Kyber: {pqc_m.get('using_real_kyber', False)}).",
            "QSDC: superdense-style transmission with noise and fidelity in the pipeline.",
            "Repro: evaluation seed and splits documented (EVAL_RANDOM_SEED, stratified split).",
        ],
        "show_here": ["Security (agents + timeline)", "Reports (evidence metrics)"],
        "metrics": {
            "n_qubits": N_QUBITS,
            "n_layers": N_LAYERS,
            "eval_seed": EVAL_RANDOM_SEED,
            "hybrid_backend": hybrid,
            "vqc_only": vqc_only,
            "rolling_accuracy": qml_m.get("rolling_accuracy"),
        },
    }

    proof: Dict[str, Any] = {
        "id": "working_proof",
        "title": "Working Proof / Progress",
        "max_points": 10,
        "one_liner": "Runnable FastAPI backend + React UI with exports and audit traces.",
        "evidence": [
            f"Live cycles: {total_cycles}; auditable trace entries: {n_traces}",
            f"Session validation: {'confusion matrix + accuracy ' + f'{acc:.1%}' if has_validation else 'run more cycles for matrix'}",
            "Exports: benchmark pack (metrics CSV, benchmark.json, evidence.json, cycle_trace.jsonl).",
            "Offline: python scripts/run_evaluation.py for reproducible results.json.",
            ("Strict demo guard: ON (disclose to judges)" if strict_on else "Strict demo guard: OFF"),
        ],
        "show_here": ["Reports", "Modes (Run cycle)", "export buttons"],
        "metrics": {
            "trace_count": n_traces,
            "alert_records": len(alert_history),
            "has_confusion": confusion is not None,
        },
    }

    present: Dict[str, Any] = {
        "id": "presentation",
        "title": "Presentation Clarity",
        "max_points": 10,
        "one_liner": "Guided flow, Judge Mode, charts, wallboard, theme, shortcuts, branded PDF.",
        "evidence": [
            "Cover → Setup → Live matches a story arc for demos.",
            "This tab lists rubric ↔ evidence; use Presentation mode + Wallboard for distance viewing.",
            "Keyboard shortcuts (?), dark/light theme, PDF from Reports.",
        ],
        "show_here": ["Judge Mode", "Wallboard + Presentation toggle"],
    }

    criteria: List[Dict[str, Any]] = [idea, unique, quantum, proof, present]

    return {
        "disclaimer": "Maximum score is decided by judges. This panel inventories application evidence per criterion (10 points each).",
        "criteria": criteria,
        "totals": {
            "max_points": 50,
            "criteria_count": 5,
        },
    }
