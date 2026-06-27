"""
SECUREQ API server for React dashboard.
"""
import os
import json
import threading
from datetime import datetime
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agents.orchestrator import Orchestrator
from core.config import BASE_DIR
from core.logger import get_logger
from core.rubric_evidence import build_rubric_scorecard
from quantum.vqc_circuit import get_vqc_circuit_blueprint
from quantum.superdense_coding import get_superdense_circuit_blueprint, resolve_superdense_bits

logger = get_logger("APIServer")

app = FastAPI(title="SECUREQ API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_lock = threading.Lock()
_orchestrator: Optional[Orchestrator] = None


class LiveLoopRequest(BaseModel):
    interval_seconds: float = 5.0


class ScenarioRequest(BaseModel):
    mode: str


class StrictModeRequest(BaseModel):
    enabled: bool


class BatchCycleRequest(BaseModel):
    cycles: int = 5
    # Speed knobs for batch mode: fewer simulator shots + skip QASM.
    qsdc_shots: int = 8
    include_qasm: bool = False


class SingleCycleRequest(BaseModel):
    """Interactive cycle: optional QSDC shots + skip QASM for faster UI refresh."""
    qsdc_shots: Optional[int] = None
    include_qasm: bool = False


def get_orchestrator() -> Orchestrator:
    global _orchestrator
    with _lock:
        if _orchestrator is None:
            orch = Orchestrator()
            if not orch.initialize_all():
                raise RuntimeError("Orchestrator initialization failed")
            _orchestrator = orch
        return _orchestrator


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    orch = get_orchestrator()
    return orch.get_status()


@app.get("/api/dashboard")
def dashboard():
    orch = get_orchestrator()
    data = orch.monitor.get_dashboard_data()
    data["status"] = orch.get_status()
    data["cycle_traces"] = orch.get_cycle_traces()[-40:]
    data["hybrid_backend"] = getattr(orch.qml, "_hybrid_backend", "rf")
    data["vqc_only"] = bool(getattr(orch.qml, "_vqc_only", False))
    data["rubric"] = build_rubric_scorecard(orch)
    data["vqc_circuit"] = get_vqc_circuit_blueprint()
    bits = resolve_superdense_bits(data.get("last_pipeline_result"))
    data["qsdc_circuit"] = get_superdense_circuit_blueprint(bits)
    return data


@app.get("/api/circuit/vqc")
def vqc_circuit():
    """VQC topology for dashboard visualization (no inference; static blueprint)."""
    return get_vqc_circuit_blueprint()


@app.get("/api/circuit/qsdc")
def qsdc_circuit():
    """Superdense coding topology (2-qubit blueprint for dashboard)."""
    orch = get_orchestrator()
    dash = orch.monitor.get_dashboard_data()
    bits = resolve_superdense_bits(dash.get("last_pipeline_result"))
    return get_superdense_circuit_blueprint(bits)


@app.get("/api/rubric-evidence")
def rubric_evidence():
    orch = get_orchestrator()
    return build_rubric_scorecard(orch)


@app.post("/api/cycle")
def run_cycle(req: SingleCycleRequest = SingleCycleRequest()):
    orch = get_orchestrator()
    qsdc: Optional[int] = None
    if req.qsdc_shots is not None:
        qsdc = max(4, min(int(req.qsdc_shots), 4096))
    result = orch.run_single_cycle(
        qsdc_shots=qsdc,
        include_qsdc_qasm=bool(req.include_qasm),
    )
    return {"ok": True, "result": result}


@app.post("/api/cycle/batch")
def run_cycle_batch(req: BatchCycleRequest):
    orch = get_orchestrator()
    cycles = max(1, min(int(req.cycles), 500))
    summary = orch.run_batch_cycles(
        cycles,
        qsdc_shots=req.qsdc_shots,
        include_qsdc_qasm=bool(req.include_qasm),
    )
    return {"ok": True, "summary": summary}


@app.post("/api/live/start")
def start_live_loop(req: LiveLoopRequest):
    orch = get_orchestrator()
    orch.start_live_loop(interval_seconds=req.interval_seconds)
    return {"ok": True, "interval_seconds": req.interval_seconds}


@app.post("/api/live/stop")
def stop_live_loop():
    orch = get_orchestrator()
    orch.stop_live_loop()
    return {"ok": True}


@app.post("/api/scenario")
def set_scenario(req: ScenarioRequest):
    orch = get_orchestrator()
    orch.set_demo_scenario(req.mode)
    return {"ok": True, "mode": req.mode}


@app.post("/api/strict-mode")
def set_strict_mode(req: StrictModeRequest):
    orch = get_orchestrator()
    orch.set_strict_demo_mode(req.enabled)
    return {"ok": True, "strict_demo_mode": req.enabled}


@app.post("/api/export/benchmark")
def export_benchmark():
    orch = get_orchestrator()
    export_dir = os.path.join(BASE_DIR, "exports")
    os.makedirs(export_dir, exist_ok=True)

    metrics_path = os.path.join(export_dir, "metrics.csv")
    report_path = os.path.join(export_dir, "session_report.txt")
    benchmark_path = os.path.join(export_dir, "benchmark.json")

    orch.monitor.export_metrics_csv(metrics_path)
    report = orch.monitor.generate_report()
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    dashboard_data = orch.monitor.get_dashboard_data()
    dashboard_data["rubric"] = build_rubric_scorecard(orch)
    trace_path = os.path.join(export_dir, "cycle_trace.jsonl")
    with open(trace_path, "w", encoding="utf-8") as tf:
        for row in orch.get_cycle_traces():
            tf.write(json.dumps(row, default=str) + "\n")

    evidence_path = os.path.join(export_dir, "evidence.json")
    with open(evidence_path, "w", encoding="utf-8") as ef:
        json.dump(
            {
                "detection_metrics": dashboard_data.get("evidence", {}),
                "rubric": dashboard_data.get("rubric", {}),
            },
            ef,
            indent=2,
        )

    with open(benchmark_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "created_at": datetime.utcnow().isoformat() + "Z",
                "benchmark": dashboard_data.get("benchmark", {}),
                "evidence": dashboard_data.get("evidence", {}),
                "rubric": build_rubric_scorecard(orch),
                "status": orch.get_status(),
                "hybrid_backend": getattr(orch.qml, "_hybrid_backend", "rf"),
                "vqc_only": bool(getattr(orch.qml, "_vqc_only", False)),
                "path_comparison": orch.monitor.get_path_comparison(),
            },
            f,
            indent=2,
        )

    return {
        "ok": True,
        "files": {
            "metrics_csv": metrics_path,
            "session_report": report_path,
            "benchmark_json": benchmark_path,
            "cycle_trace_jsonl": trace_path,
            "evidence_json": evidence_path,
        },
    }


@app.post("/api/export/trace")
def export_trace():
    orch = get_orchestrator()
    export_dir = os.path.join(BASE_DIR, "exports")
    os.makedirs(export_dir, exist_ok=True)
    trace_path = os.path.join(export_dir, "cycle_trace.jsonl")
    with open(trace_path, "w", encoding="utf-8") as tf:
        for row in orch.get_cycle_traces():
            tf.write(json.dumps(row, default=str) + "\n")
    return {"ok": True, "file": trace_path}
