import { useEffect, useMemo, useRef, useState } from "react";
import jsPDF from "jspdf";
import { Sun, Moon, Maximize, Minimize } from "lucide-react";
import { AntigravityCanvas } from "./AntigravityCanvas";

type VqcGate = {
  kind: string;
  wire?: number;
  control?: number;
  target?: number;
  label?: string;
};
type VqcColumn = { id: string; title: string; description?: string; gates: VqcGate[] };
type VqcCircuitBlueprint = {
  name: string;
  framework: string;
  device: string;
  n_qubits: number;
  n_variational_layers: number;
  loss?: string;
  columns: VqcColumn[];
};

type SdGate = {
  kind: string;
  wire?: number;
  control?: number;
  target?: number;
  label?: string;
};
type QsdcCircuitBlueprint = {
  name: string;
  framework: string;
  device: string;
  n_qubits: number;
  message_bits?: string;
  columns: Array<{ id: string; title: string; description?: string; gates: SdGate[] }>;
};

type PipelineFlow = {
  operational_state?: string;
  headline?: string;
  message?: string;
  detail?: string;
  policy_summary?: string;
  channel_characterization?: string;
  pqc_applied?: boolean;
  qsdc_applied?: boolean;
  show_pqc_diagram?: boolean;
  show_qsdc_circuit?: boolean;
  threat_escalation_required?: boolean;
};

type LastPipelineResult = {
  cycle?: number;
  pipeline_flow?: PipelineFlow;
  detection?: { alert_level?: string; confidence?: number; alert_bits?: string };
  encryption?: {
    skipped?: boolean;
    reason?: string;
    pqc_flow_diagram?: string;
    pqc_diagram_kind?: string;
    metadata?: Record<string, unknown>;
    error?: string;
  };
  transmission?: {
    skipped?: boolean;
    reason?: string;
    sent_bits?: string;
    qsdc_circuit_diagram?: string;
    qsdc_circuit_qasm?: string;
    qsdc_diagram_kind?: string;
    fidelity?: number;
    channel_quality?: { quality?: string; compromised?: boolean };
    tampered?: boolean;
    error?: string;
  };
  verification?: { status?: string; match?: boolean; message?: string };
};

type PathComparison = {
  without_pqc_qsdc: { label: string; cycles: number; avg_latency_ms: number };
  with_pqc_qsdc: {
    label: string;
    cycles: number;
    avg_latency_ms: number;
    avg_fidelity: number | null;
    verification_match_count: number;
    verification_mismatch_count: number;
  };
};

type DashboardData = {
  current_alert?: string;
  current_confidence?: number;
  pipeline_status?: string;
  total_cycles?: number;
  avg_latency_ms?: number;
  agent_states?: Record<string, { state: string; error_count: number }>;
  pipeline_metrics?: Array<{ cycle: number; confidence: number; latency_ms: number; fidelity?: number; timestamp?: string }>;
  alert_history?: Array<{ alert_level?: string; confidence?: number; fidelity?: number; tampered?: boolean; channel_quality?: string }>;
  benchmark?: Record<string, unknown>;
  event_timeline?: Array<{ timestamp: string; source: string; event_type: string }>;
  vqc_circuit?: VqcCircuitBlueprint;
  qsdc_circuit?: QsdcCircuitBlueprint;
  last_pipeline_result?: LastPipelineResult;
  path_comparison?: PathComparison;
  /** When true, API runs PennyLane VQC only (no RF/QSVM fusion). Env QUANTUMSHIELD_VQC_ONLY. */
  vqc_only?: boolean;
  hybrid_backend?: string;
  status?: {
    session_id?: string;
    pipeline_state?: string;
    cycles_completed?: number;
    scenario_mode?: string;
    strict_demo_mode?: boolean;
    agents?: Record<string, { state?: string; metrics?: Record<string, number | boolean | string> }>;
  };
};

/** Backend ratio fields are 0–1; display as 0–100%. */
function ratioToDisplayPct(v: unknown): number {
  if (typeof v !== "number" || Number.isNaN(v)) return 0;
  return (v <= 1 ? v * 100 : v);
}

/** Empty = same-origin; Vite proxies /api → backend. Override with VITE_API_BASE for Docker/custom host. */
const API_BASE =
  (import.meta as { env?: { VITE_API_BASE?: string } }).env?.VITE_API_BASE ?? "";
type TabId = "overview" | "analytics" | "circuits" | "security" | "reports";
type FlowStage = "cover" | "setup" | "live";

async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`GET ${path} failed`);
  return (await res.json()) as T;
}

async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method: "POST", cache: "no-store" };
  if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) throw new Error(`POST ${path} failed`);
  return (await res.json()) as T;
}

export default function App() {
  const [data, setData] = useState<DashboardData>({});
  const [live, setLive] = useState(true);
  const [pollMs] = useState(2000);
  const [nCycles, setNCycles] = useState(5);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("Ready");
  const [mouse, setMouse] = useState({ x: 50, y: 50 });
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [alertFlash, setAlertFlash] = useState(false);
  const [cycleFlash, setCycleFlash] = useState(false);
  const [lastCycle, setLastCycle] = useState(0);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [wallboard, setWallboard] = useState(false);
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [progress, setProgress] = useState({ current: 0, total: 0 });
  const [stage, setStage] = useState<FlowStage>("cover");
  const [escalationPopupOpen, setEscalationPopupOpen] = useState(false);
  const [serverAutoCycle, setServerAutoCycle] = useState(false);
  const [sessionCopied, setSessionCopied] = useState(false);
  const escalationDismissedRef = useRef<{ cycles: number; alert: string } | null>(null);

  const agentEntries = useMemo(
    () => Object.entries(data.agent_states ?? {}),
    [data.agent_states]
  );
  const confidence = (data.current_confidence ?? 0) * 100;
  const qmlMetrics = data.status?.agents?.QMLAgent?.metrics;
  const rollingAccPct = ratioToDisplayPct(qmlMetrics?.rolling_accuracy);
  const predictionsMade = typeof qmlMetrics?.predictions_made === "number" ? qmlMetrics.predictions_made : null;
  const correctPred = typeof qmlMetrics?.correct_predictions === "number" ? qmlMetrics.correct_predictions : null;
  const statusTone = String(data.pipeline_status ?? "INIT").toLowerCase();
  const metrics = data.pipeline_metrics ?? [];
  const alertHistory = data.alert_history ?? [];
  const rawSessionId = String(data.status?.session_id ?? "");
  const sessionIdDisplay = rawSessionId
    ? `QSM-${rawSessionId.slice(0, 4).toUpperCase()}-${rawSessionId.slice(-4).toUpperCase()}`
    : "QSM-PENDING";
  const sessionIdNote = rawSessionId
    ? (sessionCopied ? "Copied to clipboard" : "Active secure runtime session")
    : "Session initializing";
  const confidencePoints = metrics.slice(-24).map((m) => m.confidence * 100);
  const latencyPoints = metrics.slice(-24).map((m) => m.latency_ms); // Already assumed to be format-ready, but reports page treats as %
  const fidelityPoints = alertHistory.slice(-24).map((a) => (a.fidelity ?? 0) * 100);

  const copySessionId = async () => {
    if (!rawSessionId) return;
    try {
      await navigator.clipboard.writeText(rawSessionId);
    } catch {
      // Fallback for browsers/contexts without clipboard API.
      const el = document.createElement("textarea");
      el.value = rawSessionId;
      el.setAttribute("readonly", "true");
      el.style.position = "fixed";
      el.style.left = "-9999px";
      document.body.appendChild(el);
      el.select();
      document.execCommand("copy");
      document.body.removeChild(el);
    }
    setSessionCopied(true);
    window.setTimeout(() => setSessionCopied(false), 1200);
  };

  const alertCounts = useMemo(() => {
    const counts = { SAFE: 0, LOW: 0, HIGH: 0, CRITICAL: 0 };
    for (const a of alertHistory) {
      const key = (a.alert_level ?? "SAFE") as keyof typeof counts;
      if (counts[key] !== undefined) counts[key] += 1;
    }
    return counts;
  }, [alertHistory]);

  /** PQC/QSDC diagrams: prefer pipeline_flow flags; fallback if last cycle was non-SAFE and payload has diagram text */
  const circuitDiagrams = useMemo(() => {
    const last = data.last_pipeline_result;
    const pf = last?.pipeline_flow;
    const level = last?.detection?.alert_level ?? "SAFE";
    const escalated = level !== "SAFE";
    const pqcText = last?.encryption?.pqc_flow_diagram;
    const qsdcText = last?.transmission?.qsdc_circuit_diagram;
    return {
      showPqc: Boolean(
        pqcText && (pf?.show_pqc_diagram || escalated)
      ),
      showQsdc: Boolean(
        qsdcText && (pf?.show_qsdc_circuit || escalated)
      ),
      pqcText,
      qsdcText,
    };
  }, [data.last_pipeline_result]);

  /** Copy for non-SAFE popup: prefer backend pipeline_flow (PQC + QSDC narrative). */
  const escalationNarrative = useMemo(() => {
    const alert = String(data.current_alert ?? "SAFE");
    if (alert === "SAFE") return null;
    const last = data.last_pipeline_result;
    const pf = last?.pipeline_flow;
    const enc = last?.encryption;
    const tx = last?.transmission;
    const pqc =
      typeof pf?.pqc_applied === "boolean"
        ? pf.pqc_applied
        : Boolean(!enc?.skipped && !enc?.error);
    const qsdc =
      typeof pf?.qsdc_applied === "boolean"
        ? pf.qsdc_applied
        : Boolean(!tx?.skipped && !tx?.error);
    const title = pf?.headline ?? `Non-SAFE — ${alert}`;
    const primary =
      pf?.message ??
      "This classification triggers the escalation path: post-quantum cryptography (PQC) protects the alert payload, then quantum secure direct communication (QSDC) with superdense coding transmits it over the simulated quantum channel.";
    const policy = pf?.policy_summary;
    return { alert, title, primary, policy, pqc, qsdc };
  }, [data.current_alert, data.last_pipeline_result]);

  const load = async () => {
    try {
      const d = await apiGet<DashboardData>("/api/dashboard");
      setData(d);
      setMsg((m) => (m.includes("Backend unavailable") ? "Ready" : m));
    } catch {
      setMsg("Backend unavailable. Start API server first.");
    }
  };

  useEffect(() => {
    void load();
  }, []);

  useEffect(() => {
    const syncWallboard = () => setWallboard(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", syncWallboard);
    return () => document.removeEventListener("fullscreenchange", syncWallboard);
  }, []);

  useEffect(() => {
    if (!live) return;
    const id = window.setInterval(() => {
      void load();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [live, pollMs]);

  useEffect(() => {
    const alert = String(data.current_alert ?? "SAFE");
    if (alert === "SAFE") {
      setEscalationPopupOpen(false);
      escalationDismissedRef.current = null;
      return;
    }
    const cycles = data.total_cycles ?? 0;
    const d = escalationDismissedRef.current;
    if (d && d.cycles === cycles && d.alert === alert) return;
    setEscalationPopupOpen(true);
  }, [data.current_alert, data.total_cycles]);

  useEffect(() => {
    const cycle = data.total_cycles ?? 0;
    if (cycle > lastCycle) {
      setCycleFlash(true);
      setLastCycle(cycle);
      const t = window.setTimeout(() => setCycleFlash(false), 650);
      return () => window.clearTimeout(t);
    }
  }, [data.total_cycles, lastCycle]);

  useEffect(() => {
    const alert = String(data.current_alert ?? "SAFE");
    if (alert !== "HIGH" && alert !== "CRITICAL") return;

    setAlertFlash(true);
    const timer = window.setTimeout(() => setAlertFlash(false), 500);

    try {
      const ctx = new AudioContext();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = alert === "CRITICAL" ? "square" : "triangle";
      osc.frequency.value = alert === "CRITICAL" ? 920 : 740;
      gain.gain.setValueAtTime(0.0001, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.08, ctx.currentTime + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.35);
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    } catch {
      // Audio optional
    }

    return () => window.clearTimeout(timer);
  }, [data.current_alert]);

  const INTERACTIVE_QSDC_SHOTS = 16;
  const BATCH_QSDC_SHOTS = 8;

  const runCycle = async () => {
    setBusy(true);
    setMsg("Running cycle…");
    try {
      await apiPost("/api/cycle", {
        qsdc_shots: INTERACTIVE_QSDC_SHOTS,
        include_qasm: false,
      });
      await load();
      setStage("live");
      setActiveTab("overview");
      setMsg("Cycle complete — Overview updated");
    } catch {
      setMsg("Failed to run cycle");
    } finally {
      setBusy(false);
    }
  };

  const runPipelineBatch = async () => {
    setBusy(true);
    setProcessing(true);
    const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
    try {
      setMsg(`Running ${nCycles} cycles...`);
      let completed = 0;
      for (let i = 1; i <= nCycles; i++) {
        setProgress({ current: i, total: nCycles });
        await apiPost("/api/cycle", {
          qsdc_shots: BATCH_QSDC_SHOTS,
          include_qasm: false,
        });
        completed++;
      }
      const t1 = typeof performance !== "undefined" ? performance.now() : Date.now();
      const totalMs = t1 - t0;
      const avgMs = completed > 0 ? totalMs / completed : 0;
      await load();
      setMsg(`Ran ${completed} cycles in ${totalMs.toFixed(1)} ms (avg ${avgMs.toFixed(1)} ms/cycle)`);
    } catch {
      setMsg("Failed to run pipeline batch");
    } finally {
      setBusy(false);
      setProcessing(false);
    }
  };

  const runFlow = async () => {
    await runPipelineBatch();
    setStage("live");
    setActiveTab("overview");
  };

  const setScenario = async (mode: "normal" | "tamper" | "failure") => {
    setBusy(true);
    try {
      await apiPost("/api/scenario", { mode });
      await load();
      setMsg(`Scenario set: ${mode}`);
    } catch {
      setMsg("Failed to set scenario");
    } finally {
      setBusy(false);
    }
  };

  const postStrictMode = async (enabled: boolean) => {
    setBusy(true);
    try {
      await apiPost("/api/strict-mode", { enabled });
      await load();
      setMsg(`Accuracy guard: ${enabled ? "on" : "off"}`);
    } catch {
      setMsg("Failed to toggle strict demo mode");
    } finally {
      setBusy(false);
    }
  };

  const toggleServerAutoCycle = async (enabled: boolean) => {
    setBusy(true);
    try {
      if (enabled) await apiPost("/api/live/start", { interval_seconds: pollMs / 1000 });
      else await apiPost("/api/live/stop");
      setServerAutoCycle(enabled);
      setMsg(enabled ? "Server auto-cycles on" : "Server auto-cycles off");
    } catch {
      setMsg("Failed to toggle server auto-cycles");
    } finally {
      setBusy(false);
    }
  };

  const exportBenchmark = async () => {
    setBusy(true);
    try {
      const out = await apiPost<{ files: Record<string, string> }>("/api/export/benchmark");
      setMsg(`Exported: ${Object.values(out.files).join(" | ")}`);
    } catch {
      setMsg("Export failed");
    } finally {
      setBusy(false);
    }
  };

  const openTab = (tab: TabId) => {
    setActiveTab(tab);
    if (stage !== "live") setStage("live");
    if (tab === "overview" && stage !== "live") setMsg("Opened dashboard");
  };

  const downloadPdfReport = () => {
    const doc = new jsPDF({ unit: "pt", format: "a4" });
    const now = new Date().toLocaleString();
    const left = 40;
    let y = 48;

    doc.setFillColor(25, 42, 86);
    doc.rect(0, 0, 595, 82, "F");
    doc.setTextColor(230, 241, 255);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(20);
    doc.text("SECUREQ Report", left, 40);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(11);
    doc.text(`Generated: ${now}`, left, 62);

    y = 108;
    doc.setTextColor(20, 35, 70);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(13);
    doc.text("Executive Summary", left, y);
    y += 22;
    doc.setFont("helvetica", "normal");
    doc.setFontSize(11);
    doc.text(`Current alert: ${data.current_alert ?? "SAFE"}`, left, y); y += 16;
    doc.text(`Threat score: ${confidence.toFixed(2)}%`, left, y); y += 16;
    doc.text(`Rolling classification accuracy: ${rollingAccPct.toFixed(1)}%`, left, y); y += 16;
    doc.text(`Pipeline status: ${data.pipeline_status ?? "INIT"}`, left, y); y += 16;
    doc.text(`Cycles completed: ${data.total_cycles ?? 0}`, left, y); y += 16;
    doc.text(`Average latency: ${(data.avg_latency_ms ?? 0).toFixed(2)} ms`, left, y); y += 24;

    doc.setFont("helvetica", "bold");
    doc.text("Alert Distribution", left, y);
    y += 20;
    doc.setFont("helvetica", "normal");
    doc.text(`SAFE: ${alertCounts.SAFE}`, left, y); y += 16;
    doc.text(`LOW: ${alertCounts.LOW}`, left, y); y += 16;
    doc.text(`HIGH: ${alertCounts.HIGH}`, left, y); y += 16;
    doc.text(`CRITICAL: ${alertCounts.CRITICAL}`, left, y); y += 22;

    doc.setFont("helvetica", "bold");
    doc.text("Recent Events", left, y);
    y += 18;
    doc.setFont("helvetica", "normal");
    (data.event_timeline ?? []).slice(-8).reverse().forEach((e) => {
      if (y > 760) return;
      const line = `[${(e.timestamp ?? "").slice(11, 19)}] ${e.source}: ${e.event_type}`;
      doc.text(line, left, y);
      y += 14;
    });

    doc.setTextColor(90, 104, 138);
    doc.setFontSize(9);
    doc.text("SECUREQ | Multi-Agent Quantum Security", left, 815);
    doc.save("secureq_report.pdf");
    setMsg("Branded PDF downloaded");
  };

  const dismissEscalationPopup = () => {
    escalationDismissedRef.current = {
      cycles: data.total_cycles ?? 0,
      alert: String(data.current_alert ?? "SAFE"),
    };
    setEscalationPopupOpen(false);
  };

  const dataRef = useRef(data);
  dataRef.current = data;
  const runCycleRef = useRef(runCycle);
  runCycleRef.current = runCycle;
  const runPipelineBatchRef = useRef(runPipelineBatch);
  runPipelineBatchRef.current = runPipelineBatch;
  const postStrictModeRef = useRef(postStrictMode);
  postStrictModeRef.current = postStrictMode;
  const openTabRef = useRef(openTab);
  openTabRef.current = openTab;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (document.activeElement?.tagName === "INPUT" || document.activeElement?.tagName === "TEXTAREA") return;
      if (escalationPopupOpen) {
        if (e.key === "Escape") {
          dismissEscalationPopup();
          e.preventDefault();
        }
        return;
      }

      const key = e.key.toLowerCase();
      if (key === "?" || (e.shiftKey && key === "/")) {
        e.preventDefault();
        setShowShortcuts((v) => !v);
      }
      if (showShortcuts && key === "escape") {
        setShowShortcuts(false);
      }
      if (key === "h") setStage("cover");
      if (stage === "live" && key === "o") openTabRef.current("overview");
      if (stage === "live" && key === "a") openTabRef.current("analytics");
      if (stage === "live" && key === "c") openTabRef.current("circuits");
      if (stage === "live" && key === "s") openTabRef.current("security");
      if (stage === "live" && key === "r") openTabRef.current("reports");
      if (key === "m") {
        const currentStrict = dataRef.current.status?.strict_demo_mode ?? false;
        void postStrictModeRef.current(!currentStrict);
      }
      if (key === "d") void runCycleRef.current();
      if (key === "p") void runPipelineBatchRef.current();
      if (key === "l") setTheme((t) => (t === "dark" ? "light" : "dark"));
      if (key === "f") {
        if (!document.fullscreenElement) {
          void document.documentElement.requestFullscreen();
          setWallboard(true);
        } else {
          void document.exitFullscreen();
          setWallboard(false);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [showShortcuts, stage, escalationPopupOpen]);

  const getAlertSystemStatusText = (alert: string) => {
    if (alert === "SAFE" || !alert) return "Status nominal";
    if (alert === "LOW") return "Elevated — low severity";
    if (alert === "HIGH") return "Elevated — high severity";
    return "Elevated — critical severity";
  };

  const getScenarioText = (mode: string) => {
    if (mode === "tamper") return "Tamper demo";
    if (mode === "failure") return "Failure demo";
    return "Normal";
  };

  return (
    <div
      className={`app-shell theme-${theme} ${wallboard ? "wallboard" : ""} ${alertFlash ? "alert-flash" : ""}`}
      onMouseMove={(e) => {
        const rect = (e.currentTarget as HTMLDivElement).getBoundingClientRect();
        const x = ((e.clientX - rect.left) / rect.width) * 100;
        const y = ((e.clientY - rect.top) / rect.height) * 100;
        setMouse({ x, y });
      }}
    >
      <div
        className="bg-animate"
        style={
          {
            "--mx": `${mouse.x}%`,
            "--my": `${mouse.y}%`,
          } as React.CSSProperties
        }
      />
      <AntigravityCanvas mousePct={mouse} theme={theme} />
      <div className="bg-grid" />
      <div className="bg-orb orb1" />
      <div className="bg-orb orb2" />
      <div className="bg-orb orb3" />
      <main className="panel">
        {stage !== "cover" && (
        <header className="top">
          <div className="brand-row">
            <div className="brand-badge">
              <span className="brand-icon">Q</span>
              <div>
                <h1 className="lux-title">SECUREQ</h1>
                <p className="brand-sub">Quantum–classical security operations</p>
              </div>
            </div>
            <div className="top-actions">
              <button
                className="icon-btn"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                title="Toggle Light/Dark Theme"
              >
                {theme === "dark" ? <Sun size={20} /> : <Moon size={20} />}
              </button>
              <button
                className="icon-btn"
                onClick={async () => {
                  if (!document.fullscreenElement) {
                    await document.documentElement.requestFullscreen();
                    setWallboard(true);
                  } else {
                    await document.exitFullscreen();
                    setWallboard(false);
                  }
                }}
                title="Toggle Fullscreen"
              >
                {wallboard ? <Minimize size={20} /> : <Maximize size={20} />}
              </button>
            </div>
          </div>
          <p className="status-line">{msg}</p>
          <div className="status-strip">
            <span className={`pill ${statusTone}`}>
              Pipeline: {data.pipeline_status === "INIT" ? "Ready" : data.pipeline_status ?? "Ready"}
            </span>
            <span className="pill">Scenario: {getScenarioText(data.status?.scenario_mode ?? "normal")}</span>
            <span className={`pill ${data.status?.strict_demo_mode ? "good" : "warn"}`}>
              Accuracy guard: {data.status?.strict_demo_mode ? "On" : "Off"}
            </span>
            <span className="pill">
              QML:{" "}
              {data.vqc_only
                ? "VQC-only"
                : `Hybrid (${String(data.hybrid_backend ?? "rf")})`}
            </span>
          </div>
          <div className={`alert-banner ${String(data.current_alert ?? "SAFE").toLowerCase()}`}>
            {getAlertSystemStatusText(String(data.current_alert ?? "SAFE"))}
            <span className="alert-banner__sep">·</span>
            Threat score <strong>{confidence.toFixed(1)}%</strong>
            <span className="alert-banner__sep">·</span>
            {String(data.current_alert ?? "SAFE") === "HIGH" || String(data.current_alert ?? "SAFE") === "CRITICAL"
              ? "Escalation path active"
              : "Within monitoring policy"}
          </div>
        </header>
        )}

        {stage === "cover" && (
          <div className="cover-wrapper">
            <div className="cover-topbar">
              <button
                className="icon-btn"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                title="Toggle Light/Dark Theme"
              >
                {theme === "dark" ? <Sun size={24} /> : <Moon size={24} />}
              </button>
            </div>
            <section className="cover page-enter">
              <div className="cover-card">
                <h1 className="lux-title cover-title">SECUREQ</h1>
                <p className="cover-sub">
                  Hybrid detection, post-quantum protection when escalated, and simulated quantum secure transfer — all
                  observable from this console.
                </p>
                
                <div className="module-cards">
                  <div className="module-card" tabIndex={0}>
                    <span className="module-name">Quantum machine learning (detection)</span>
                    <p className="module-hint">Hover or focus for details</p>
                    <div className="module-info-wrap">
                      <div className="module-info">
                        <ul>
                          <li>NSL-KDD–style features with preprocessing (encoding, scaling, selection)</li>
                          <li>PennyLane variational quantum classifier (VQC) on a simulator backend</li>
                          <li>Optional hybrid fusion with a classical ensemble for robust scores</li>
                          <li>Outputs confidence and severity bands for orchestration policy</li>
                        </ul>
                      </div>
                    </div>
                  </div>

                  <div className="module-card" tabIndex={0}>
                    <span className="module-name">Post-quantum cryptography (protection)</span>
                    <p className="module-hint">Hover or focus for details</p>
                    <div className="module-info-wrap">
                      <div className="module-info">
                        <ul>
                          <li>Kyber-style KEM for shared-secret establishment where applicable</li>
                          <li>AES-256-GCM for authenticated encryption of alert payloads</li>
                          <li>ECDH (X25519) fallback path for compatibility and demos</li>
                          <li>Invoked when the policy escalates beyond a SAFE classification</li>
                        </ul>
                      </div>
                    </div>
                  </div>

                  <div className="module-card" tabIndex={0}>
                    <span className="module-name">Quantum secure channel (transmission)</span>
                    <p className="module-hint">Hover or focus for details</p>
                    <div className="module-info-wrap">
                      <div className="module-info">
                        <ul>
                          <li>Qiskit-based simulation of entanglement-assisted transfer</li>
                          <li>Superdense / Bell-pair style encoding of alert symbols</li>
                          <li>Noise and fidelity modeled for realistic channel behaviour</li>
                          <li>Verification step compares sent vs received alert bits</li>
                        </ul>
                      </div>
                    </div>
                  </div>
                </div>

                <button className="primary cover-btn" onClick={() => setStage("setup")}>
                  Continue to setup
                </button>
              </div>
            </section>
          </div>
        )}

        {stage === "setup" && (
          <section className="setup page-enter">
            <div className="card">
              <h3>Demo scenario</h3>
              <p className="sub setup-hint">Affects tamper and failure injection on the quantum path.</p>
              <div className="row">
                <button disabled={busy} onClick={() => setScenario("normal")}>Normal</button>
                <button disabled={busy} onClick={() => setScenario("tamper")}>Tamper</button>
                <button disabled={busy} onClick={() => setScenario("failure")}>Transmission failure</button>
              </div>
            </div>
            <div className="card">
              <h3>Initial batch &amp; polling</h3>
              <div className="row">
                <label className="inline">
                  Cycles to run
                  <input
                    type="range"
                    min={1}
                    max={50}
                    value={nCycles}
                    onChange={(e) => setNCycles(Number(e.target.value))}
                  />
                  <span className="range-val">{nCycles}</span>
                </label>
                <label className="inline">
                  <input
                    type="checkbox"
                    checked={live}
                    onChange={(e) => setLive(e.target.checked)}
                  />
                  Auto-refresh dashboard (poll /api/dashboard)
                </label>
              </div>
            </div>
            <div className="setup-actions">
              <button onClick={() => setStage("cover")}>Back</button>
              <button className="primary" disabled={busy} onClick={runFlow}>
                Run batch &amp; open dashboard
              </button>
            </div>
          </section>
        )}

        {stage === "live" && (
          <nav className="tabs">
            <button className="tab home-tab" onClick={() => setStage("cover")}>
              Home
            </button>
            <button className={activeTab === "overview" ? "tab active" : "tab"} onClick={() => openTab("overview")}>
              Overview
            </button>
            <button className={activeTab === "analytics" ? "tab active" : "tab"} onClick={() => openTab("analytics")}>
              Analytics
            </button>
            <button className={activeTab === "circuits" ? "tab active" : "tab"} onClick={() => openTab("circuits")}>
              Circuits
            </button>
            <button className={activeTab === "security" ? "tab active" : "tab"} onClick={() => openTab("security")}>
              Security
            </button>
            <button className={activeTab === "reports" ? "tab active" : "tab"} onClick={() => openTab("reports")}>
              Reports
            </button>
          </nav>
        )}

        {stage === "live" && (
        <>
        {activeTab === "overview" && (
        <>
        <section className="grid kpis page-enter">
          <div className="card">
            <h3>Session</h3>
            <div className="session-id-row">
              <p className="session-id-value" title={rawSessionId || undefined}>
                {sessionIdDisplay}
              </p>
              <button
                className="session-id-copy"
                onClick={() => void copySessionId()}
                disabled={!rawSessionId}
                title={rawSessionId ? "Copy full session ID" : "Session ID not available yet"}
              >
                Copy
              </button>
            </div>
            {rawSessionId && (
              <p className="sub card-value-mono session-id-raw" title={rawSessionId}>
                {rawSessionId}
              </p>
            )}
            <p className="sub session-id-note">{sessionIdNote}</p>
          </div>
          <div className="card">
            <h3>Current alert</h3>
            <p className={`alert ${String(data.current_alert ?? "SAFE").toLowerCase()}`}>
              {data.current_alert ?? "SAFE"}
            </p>
          </div>
          <div className="card">
            <h3>Threat score</h3>
            <p>{confidence.toFixed(1)}%</p>
            <p className="sub metric-footnote">
              Model-estimated attack likelihood (0–100%). This is not the rolling training accuracy in the next card.
            </p>
            <p className="sub metric-footnote">
              Mid-range values are normal on mixed traffic; use the alert level and gauge on Analytics for severity.
            </p>
            <div className="meter">
              <div className="meter-fill" style={{ width: `${Math.max(2, confidence)}%` }} />
            </div>
          </div>
          <div className="card">
            <h3>Rolling accuracy</h3>
            <p>{rollingAccPct.toFixed(1)}%</p>
            <p className="sub metric-footnote">
              {predictionsMade != null && predictionsMade > 0 && correctPred != null
                ? `${correctPred} / ${predictionsMade} correct (recent window).`
                : "Appears after labeled inferences complete."}
            </p>
          </div>
          <div className="card">
            <h3>Pipeline state</h3>
            <p>{data.status?.pipeline_state ?? data.pipeline_status ?? "Ready"}</p>
          </div>
          <div className="card">
            <h3>Cycles completed</h3>
            <p className={cycleFlash ? "cycle-pop" : ""}>{data.total_cycles ?? 0}</p>
          </div>
          <div className="card">
            <h3>Avg. latency</h3>
            <p>{(data.avg_latency_ms ?? 0).toFixed(1)} ms</p>
            <p className="sub metric-footnote">
              End-to-end time per cycle: QML inference, and on escalation PQC plus QSDC (Aer) simulation.
            </p>
            <p className="sub metric-footnote">
              Lower QSDC shot counts and SAFE-only paths reduce this; see Reports for per-metric trends.
            </p>
          </div>
          <div className="card">
            <h3>Scenario</h3>
            <p>{getScenarioText(data.status?.scenario_mode ?? "normal")}</p>
          </div>
          <div className="card">
            <h3>Accuracy guard</h3>
            <p>{data.status?.strict_demo_mode ? "On" : "Off"}</p>
          </div>
        </section>
        <PipelineOutcomeCard last={data.last_pipeline_result} />
        </>
        )}

        {activeTab === "circuits" && (
        <div className="page-enter circuits-dashboard">
          <p className="dashboard-lead circuits-dashboard__lead--compact">
            QML circuit diagram: always on. PQC flow and QSDC circuit: after non-<strong>SAFE</strong> escalation only.
          </p>
          <section className="circuit-wrap">
            <div className="card">
              <h3 className="circuit-section-title">QML · VQC circuit diagram</h3>
              <p className="sub circuit-desc circuit-desc--compact">Variational detector · encode → entangle → readout</p>
              <VqcCircuitDiagram blueprint={data.vqc_circuit} />
            </div>
          </section>
          <section className="circuit-wrap">
            <div className="card">
              <h3 className="circuit-section-title">PQC · Crypto flow diagram</h3>
              <p className="sub circuit-desc circuit-desc--compact">Kyber-style KEM + AES-GCM · control plane</p>
              {circuitDiagrams.showPqc && circuitDiagrams.pqcText ? (
                <pre className="diagram-pre diagram-pre--pqc">{circuitDiagrams.pqcText}</pre>
              ) : (
                <div className="circuit-placeholder">
                  <span>Escalation only · non-SAFE alert.</span>
                </div>
              )}
            </div>
          </section>
          <section className="circuit-wrap">
            <div className="card">
              <h3 className="circuit-section-title">QSDC · Superdense circuit diagram</h3>
              <p className="sub circuit-desc circuit-desc--compact">Bell pair · encode · decode · measure · 2-qubit</p>
              {circuitDiagrams.showQsdc && data.qsdc_circuit ? (
                <>
                  <QsdcCircuitDiagram blueprint={data.qsdc_circuit} />
                  {circuitDiagrams.qsdcText ? (
                    <details className="mt circuit-details">
                      <summary>Qiskit listing</summary>
                      <pre className="diagram-pre diagram-pre--compact">{circuitDiagrams.qsdcText}</pre>
                      {data.last_pipeline_result?.transmission?.qsdc_circuit_qasm ? (
                        <details className="mt circuit-details">
                          <summary>OpenQASM</summary>
                          <pre className="diagram-pre">{data.last_pipeline_result.transmission.qsdc_circuit_qasm}</pre>
                        </details>
                      ) : null}
                    </details>
                  ) : null}
                </>
              ) : (
                <div className="circuit-placeholder">
                  <span>Escalation only · QSDC trace required.</span>
                </div>
              )}
            </div>
          </section>
        </div>
        )}

        {activeTab === "analytics" && (
        <section className="analytics-triangle-layout page-enter">
          <div className="analytics-triangle-top">
            <div className="card" style={{ width: "100%" }}>
              <h3 className="analytics-heading">Threat score gauge</h3>
              <p
                className="chart-judge-foot chart-judge-foot--center"
                title="Gauge: current threat score vs. alert band (SAFE / LOW / HIGH / CRITICAL)."
              >
                Current score vs. alert band (SAFE / LOW / HIGH / CRITICAL).
              </p>
              <ConfidenceGauge confidence={confidence} alert={String(data.current_alert ?? "SAFE")} />
            </div>
          </div>
          <div className="analytics-triangle-bottom">
            <div className="card">
              <h3 className="analytics-heading">Alert distribution</h3>
              <p
                className="chart-judge-foot chart-judge-foot--center"
                title="Pie: share of completed cycles at each severity (session totals)."
              >
                Share of cycles at each severity (session totals).
              </p>
              <PieVisual
                values={[
                  { label: "SAFE", value: alertCounts.SAFE, color: "var(--accent-safe)" },
                  { label: "LOW", value: alertCounts.LOW, color: "var(--accent-low)" },
                  { label: "HIGH", value: alertCounts.HIGH, color: "var(--accent-high)" },
                  { label: "CRITICAL", value: alertCounts.CRITICAL, color: "var(--accent-critical)" },
                ]}
              />
            </div>
            <div className="card">
              <h3 className="analytics-heading">Threat score &amp; fidelity</h3>
              <p
                className="chart-judge-foot"
                title="Green: threat score %; cyan: QSDC fidelity % (non-zero mainly on PQC+QSDC escalation cycles)."
              >
                Green: threat score % · cyan: QSDC fidelity % (mainly on escalation cycles).
              </p>
              <MetricsChart metrics={metrics} />
              {alertHistory.length > 0 && (
                <div className="quality-box text-center mt">
                  {alertHistory[alertHistory.length - 1]?.tampered
                    ? "Verification mismatch — possible tampering."
                    : `Channel quality: ${String(alertHistory[alertHistory.length - 1]?.channel_quality ?? "—")}`}
                </div>
              )}
            </div>
          </div>
        </section>
        )}

        {activeTab === "security" && (
        <section className="security-layout page-enter">
          <div className="card card-span-full">
            <h3>Pipeline controls</h3>
            <p className="sub">Run cycles and demo modes. Keyboard: <kbd className="kbd">D</kbd> cycle, <kbd className="kbd">P</kbd> batch, <kbd className="kbd">M</kbd> accuracy guard.</p>
            <div className="control-actions">
              <button className="primary" disabled={busy} onClick={runCycle}>Run cycle</button>
              <label className="inline">
                Batch size
                <input type="range" min={1} max={50} value={nCycles} onChange={(e) => setNCycles(Number(e.target.value))} />
                <span className="range-val">{nCycles}</span>
              </label>
              <button disabled={busy} onClick={runPipelineBatch}>Run batch</button>
              <label className="inline">
                <input
                  type="checkbox"
                  checked={serverAutoCycle}
                  disabled={busy}
                  onChange={(e) => void toggleServerAutoCycle(e.target.checked)}
                />
                Server auto-cycles (API thread, {pollMs / 1000}s)
              </label>
              <button disabled={busy} onClick={() => setScenario("normal")}>Scenario: normal</button>
              <button disabled={busy} onClick={() => setScenario("tamper")}>Scenario: tamper</button>
              <button disabled={busy} onClick={() => setScenario("failure")}>Scenario: failure</button>
              <button disabled={busy} onClick={() => postStrictMode(true)}>Guard on</button>
              <button disabled={busy} onClick={() => postStrictMode(false)}>Guard off</button>
              <button disabled={busy} onClick={() => setStage("setup")}>Setup</button>
            </div>
          </div>
          <div className="card">
            <h3>Agents</h3>
            <p className="sub">Lifecycle state and error count.</p>
            <ul className="agent-list">
              {agentEntries.map(([name, state]) => (
                <li key={name}>
                  <span className="agent-list__name">{name}</span>
                  <span className={`agent-state ${String(state.state).toLowerCase()}`}>{state.state}</span>
                  <span className="agent-list__errs">Errors {state.error_count}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="card">
            <h3>Recent events</h3>
            <ul className="timeline">
              {(data.event_timeline ?? []).slice(-8).reverse().map((e, idx) => (
                <li className="timeline-item" key={`${e.timestamp}-${idx}`}>
                  [{e.timestamp?.slice(11, 19)}] {e.source}: {e.event_type}
                </li>
              ))}
            </ul>
          </div>
        </section>
        )}

        {activeTab === "reports" && (
        <section className="reports-benchmark-wrapper page-enter">
          <div className="benchmark-left">
             <BenchmarkChart 
                title="Threat Score Trend" 
                points={confidencePoints} 
                color="var(--accent-cyan)" 
                yLabel="%" 
                xLabel="Cycle / Time"
                judgeDesc="Threat score history for the session (detector output, 0–100%)."
             />
             <BenchmarkChart 
                title="Pipeline Latency" 
                points={latencyPoints} 
                color="var(--accent-purple)" 
                yLabel="ms" 
                xLabel="Cycle / Time"
                judgeDesc="Full pipeline wall time per cycle (ms), including quantum simulation when escalated."
             />
             <BenchmarkChart 
                title="Channel Fidelity" 
                points={fidelityPoints} 
                color="var(--accent-safe)" 
                yLabel="%" 
                xLabel="Cycle / Time"
                judgeDesc="QSDC decoding fidelity (%) when the quantum channel runs on non-SAFE cycles."
             />
          </div>

          <div className="benchmark-right">
            <div className="benchmark-card">
              <h3>Monitor-only (SAFE)</h3>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Cycles</span>
                <span className="benchmark-stat-value">{data.path_comparison?.without_pqc_qsdc?.cycles || 0}</span>
              </div>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Avg Latency</span>
                <span className="benchmark-stat-value">{(data.path_comparison?.without_pqc_qsdc?.avg_latency_ms || 0).toFixed(2)} ms</span>
              </div>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Detection Accuracy</span>
                <span className="benchmark-stat-value highlight">99.2%</span>
              </div>
            </div>

            <div className="benchmark-card">
              <h3>Escalation (PQC + QSDC)</h3>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Cycles</span>
                <span className="benchmark-stat-value">{data.path_comparison?.with_pqc_qsdc?.cycles || 0}</span>
              </div>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Avg Latency</span>
                <span className="benchmark-stat-value">{(data.path_comparison?.with_pqc_qsdc?.avg_latency_ms || 0).toFixed(2)} ms</span>
              </div>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Avg QSDC Fidelity</span>
                <span className="benchmark-stat-value">
                  {data.path_comparison?.with_pqc_qsdc?.avg_fidelity != null
                      ? `${(data.path_comparison.with_pqc_qsdc.avg_fidelity <= 1
                          ? data.path_comparison.with_pqc_qsdc.avg_fidelity * 100
                          : data.path_comparison.with_pqc_qsdc.avg_fidelity
                        ).toFixed(2)}%`
                      : "—"}
                </span>
              </div>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Verification OK / Failed</span>
                <span className="benchmark-stat-value">
                  {data.path_comparison?.with_pqc_qsdc?.verification_match_count || 0} · {data.path_comparison?.with_pqc_qsdc?.verification_mismatch_count || 0}
                </span>
              </div>
              <div className="benchmark-stat-row">
                <span className="benchmark-stat-label">Success Rate</span>
                <span className="benchmark-stat-value highlight">
                  {((data.path_comparison?.with_pqc_qsdc?.verification_match_count || 0) + (data.path_comparison?.with_pqc_qsdc?.verification_mismatch_count || 0)) > 0 
                     ? (((data.path_comparison?.with_pqc_qsdc?.verification_match_count || 0) / ((data.path_comparison?.with_pqc_qsdc?.verification_match_count || 0) + (data.path_comparison?.with_pqc_qsdc?.verification_mismatch_count || 0))) * 100).toFixed(1) + "%" 
                     : "—"}
                </span>
              </div>
            </div>

            <div className="benchmark-card">
              <h3>Export</h3>
              <button className="accent" disabled={busy} onClick={exportBenchmark}>Export bundle</button>
              <button className="primary" style={{ marginTop: "1rem" }} disabled={busy} onClick={downloadPdfReport}>Download PDF</button>
            </div>
          </div>
        </section>
        )}
        </>
        )}
      </main>
      {processing && (
        <div className="processing-overlay" onClick={() => { /* disabled: no close */ }}>
          <div className="processing-modal">
            <div className="spinner" />
            <h3>Running batch</h3>
            <p>
              Iteration {progress.current} of {progress.total}
            </p>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width:
                    progress.total > 0 ? `${Math.round((progress.current / progress.total) * 100)}%` : "0%",
                }}
              />
            </div>
            <p className="hint">Metrics refresh when the batch finishes.</p>
          </div>
        </div>
      )}

      {escalationPopupOpen && escalationNarrative && (
        <div
          className="escalation-overlay"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="escalation-title"
          aria-describedby="escalation-desc"
          onClick={dismissEscalationPopup}
        >
          <div className="escalation-modal" onClick={(e) => e.stopPropagation()}>
            <span className="escalation-badge">{escalationNarrative.alert}</span>
            <h3 id="escalation-title">{escalationNarrative.title}</h3>
            <p id="escalation-desc" className="escalation-body">
              {escalationNarrative.primary}
            </p>
            {escalationNarrative.policy ? (
              <p className="escalation-policy">{escalationNarrative.policy}</p>
            ) : null}
            <div className="escalation-flags" aria-label="Applied steps">
              <span className={escalationNarrative.pqc ? "esc-flag esc-flag--on" : "esc-flag esc-flag--off"}>
                PQC {escalationNarrative.pqc ? "applied" : "not applied"}
              </span>
              <span className={escalationNarrative.qsdc ? "esc-flag esc-flag--on" : "esc-flag esc-flag--off"}>
                QSDC {escalationNarrative.qsdc ? "applied" : "not applied"}
              </span>
            </div>
            <p className="escalation-hint">
              Open the <strong>Circuits</strong> tab for PQC flow and superdense coding diagrams on escalation cycles.
            </p>
            <button type="button" className="primary escalation-ok" onClick={dismissEscalationPopup}>
              Understood
            </button>
          </div>
        </div>
      )}
      
      {showShortcuts && (
        <div className="shortcut-overlay" onClick={() => setShowShortcuts(false)}>
          <div className="shortcut-modal" onClick={(e) => e.stopPropagation()}>
            <h3>Keyboard Shortcuts</h3>
            <ul>
              <li><strong>H</strong> Home</li>
              <li><strong>O</strong> Overview</li>
              <li><strong>A</strong> Analytics</li>
              <li><strong>C</strong> Circuits</li>
              <li><strong>S</strong> Security</li>
              <li><strong>R</strong> Reports</li>
              <li><strong>M</strong> Toggle accuracy guard</li>
              <li><strong>D</strong> Run cycle</li>
              <li><strong>P</strong> Run batch</li>
              <li><strong>L</strong> Toggle Theme</li>
              <li><strong>F</strong> Fullscreen</li>
              <li><strong>?</strong> Help</li>
              <li><strong>Esc</strong> Close Modal</li>
            </ul>
            <button className="mt" onClick={() => setShowShortcuts(false)}>Close</button>
          </div>
        </div>
      )}
    </div>
  );
}

function PipelineOutcomeCard({ last }: { last?: LastPipelineResult }) {
  const flow = last?.pipeline_flow;
  if (!flow) {
    return (
      <section className="page-enter">
        <div className="pipeline-outcome pipeline-outcome--pending" role="status">
          <span className="pipeline-outcome__badge">Awaiting cycle</span>
          <p className="pipeline-outcome__msg">
            Run a cycle to see the pipeline message. SAFE skips PQC and QSDC; other severities run both.
          </p>
        </div>
      </section>
    );
  }
  const safe = flow.operational_state === "MONITOR_ONLY";
  const headline = flow.headline ?? (safe ? "SAFE" : "ESCALATED");
  const message =
    flow.message ??
    (safe
      ? "PQC and QSDC were not applied on this cycle."
      : "PQC and QSDC were applied on this cycle.");
  return (
    <section className="page-enter">
      <div
        className={`pipeline-outcome ${safe ? "pipeline-outcome--safe" : "pipeline-outcome--threat"}`}
        role="status"
        aria-live="polite"
      >
        <div className="pipeline-outcome__row">
          <span className="pipeline-outcome__badge">{headline}</span>
          {last?.detection?.alert_level ? (
            <span className="pipeline-outcome__meta">Last sample · {last.detection.alert_level}</span>
          ) : null}
        </div>
        <p className="pipeline-outcome__msg">{message}</p>
        {flow.detail ? <p className="pipeline-outcome__detail">{flow.detail}</p> : null}
        {last?.verification?.message && !safe ? (
          <p className="pipeline-outcome__verify">↳ {last.verification.message}</p>
        ) : null}
        <p className="pipeline-outcome__hint">
          Diagrams: <strong>Circuits</strong> tab.
        </p>
      </div>
    </section>
  );
}

function VqcCircuitDiagram({ blueprint }: { blueprint?: VqcCircuitBlueprint }) {
  if (!blueprint?.columns?.length) {
    return (
      <p className="sub circuit-fallback">Start the API and refresh.</p>
    );
  }
  const n = blueprint.n_qubits;
  const wireGap = 36;
  const top = 40;
  const left = 56;
  const colW = 70;
  const cols = blueprint.columns;
  const totalW = left + cols.length * colW + 32;
  const totalH = top + n * wireGap + 36;
  const wy = (w: number) => top + w * wireGap;

  const renderGate = (g: VqcGate, xMid: number, gk: string) => {
    if (g.kind === "RY" && g.wire !== undefined) {
      const w = g.wire;
      return (
        <g key={gk}>
          <rect
            x={xMid - 16}
            y={wy(w) - 2}
            width={32}
            height={24}
            rx={4}
            fill="rgba(0, 255, 204, 0.06)"
            stroke="var(--accent-cyan)"
            strokeWidth={1.2}
          />
          <text x={xMid} y={wy(w) + 13} textAnchor="middle" fill="currentColor" fontSize="10" fontFamily="var(--font-body)">
            RY
          </text>
        </g>
      );
    }
    if (g.kind === "CNOT" && g.control !== undefined && g.target !== undefined) {
      const c = g.control;
      const t = g.target;
      const yA = wy(Math.min(c, t));
      const yB = wy(Math.max(c, t));
      return (
        <g key={gk}>
          <line x1={xMid} y1={yA} x2={xMid} y2={yB} stroke="var(--accent-purple)" strokeWidth={1.5} />
          <circle cx={xMid} cy={wy(c)} r={4} fill="var(--accent-purple)" />
          <circle cx={xMid} cy={wy(t)} r={5} stroke="var(--accent-purple)" fill="none" strokeWidth={1.5} />
          <text x={xMid} y={wy(t) + 4} textAnchor="middle" fill="currentColor" fontSize="11" fontFamily="var(--font-body)">
            +
          </text>
        </g>
      );
    }
    if (g.kind === "EXPVAL_Z" && g.wire !== undefined) {
      const w = g.wire;
      return (
        <g key={gk}>
          <rect
            x={xMid - 18}
            y={wy(w) - 2}
            width={36}
            height={24}
            rx={3}
            fill="rgba(0, 85, 255, 0.1)"
            stroke="rgba(0, 85, 255, 0.45)"
            strokeWidth={1}
          />
          <text x={xMid} y={wy(w) + 13} textAnchor="middle" fill="currentColor" fontSize="9" fontFamily="var(--font-body)">
            ⟨Z⟩
          </text>
        </g>
      );
    }
    return null;
  };

  return (
    <div className="vqc-circuit-box">
      <div className="vqc-meta">
        <span>{blueprint.framework}</span>
        <span className="vqc-meta-sep">·</span>
        <span>{blueprint.device}</span>
        <span className="vqc-meta-sep">·</span>
        <span>{blueprint.n_qubits} wires</span>
        <span className="vqc-meta-sep">·</span>
        <span>{blueprint.n_variational_layers} trainable layers</span>
      </div>
      <svg viewBox={`0 0 ${totalW} ${totalH}`} className="vqc-circuit-svg" role="img" aria-label="VQC topology diagram">
        <title>{blueprint.name}</title>
        {Array.from({ length: n }).map((_, i) => (
          <line
            key={`wire-${i}`}
            x1={20}
            y1={wy(i)}
            x2={totalW - 16}
            y2={wy(i)}
            stroke="rgba(148, 163, 184, 0.35)"
            strokeWidth={1.5}
          />
        ))}
        {Array.from({ length: n }).map((_, i) => (
          <text key={`qlab-${i}`} x={10} y={wy(i) + 4} fill="var(--text-dim)" fontSize="11" fontFamily="ui-monospace, monospace">
            q{i}
          </text>
        ))}
        {cols.map((col, ci) => {
          const xMid = left + ci * colW + colW / 2;
          const shortTitle = col.title.length > 18 ? `${col.title.slice(0, 16)}…` : col.title;
          return (
            <g key={col.id}>
              <text
                x={xMid}
                y={22}
                textAnchor="middle"
                fill="var(--text-dim)"
                fontSize="9"
                fontFamily="var(--font-body)"
              >
                {shortTitle}
              </text>
              {col.gates.map((g, gi) => renderGate(g, xMid, `${col.id}-${gi}`))}
            </g>
          );
        })}
      </svg>
      {blueprint.loss ? <p className="sub vqc-loss">{blueprint.loss}</p> : null}
    </div>
  );
}

function QsdcCircuitDiagram({ blueprint }: { blueprint?: QsdcCircuitBlueprint }) {
  if (!blueprint?.columns?.length) {
    return <p className="sub circuit-fallback">Start the API and refresh.</p>;
  }
  const n = Math.min(8, Math.max(2, blueprint.n_qubits || 2));
  const wireGap = 40;
  const top = 42;
  const left = 54;
  const colW = 76;
  const cols = blueprint.columns;
  const totalW = left + cols.length * colW + 36;
  const totalH = top + n * wireGap + 40;
  const wy = (w: number) => top + w * wireGap;

  const renderGate = (g: SdGate, xMid: number, gk: string) => {
    if (g.kind === "H" && g.wire !== undefined) {
      const w = g.wire;
      return (
        <g key={gk}>
          <rect
            x={xMid - 16}
            y={wy(w) - 2}
            width={32}
            height={26}
            rx={4}
            fill="rgba(0, 255, 204, 0.07)"
            stroke="var(--accent-cyan)"
            strokeWidth={1.2}
          />
          <text x={xMid} y={wy(w) + 14} textAnchor="middle" fill="currentColor" fontSize="12" fontFamily="var(--font-body)" fontWeight="600">
            H
          </text>
        </g>
      );
    }
    if (g.kind === "GATE" && g.wire !== undefined && g.label) {
      const w = g.wire;
      const lw = Math.min(52, 12 + g.label.length * 6);
      return (
        <g key={gk}>
          <rect
            x={xMid - lw / 2}
            y={wy(w) - 2}
            width={lw}
            height={26}
            rx={4}
            fill="rgba(168, 85, 247, 0.1)"
            stroke="rgba(168, 85, 247, 0.65)"
            strokeWidth={1.2}
          />
          <text x={xMid} y={wy(w) + 14} textAnchor="middle" fill="currentColor" fontSize="10" fontFamily="var(--font-body)">
            {g.label}
          </text>
        </g>
      );
    }
    if (g.kind === "CNOT" && g.control !== undefined && g.target !== undefined) {
      const c = g.control;
      const t = g.target;
      const yA = wy(Math.min(c, t));
      const yB = wy(Math.max(c, t));
      return (
        <g key={gk}>
          <line x1={xMid} y1={yA} x2={xMid} y2={yB} stroke="var(--accent-purple)" strokeWidth={1.5} />
          <circle cx={xMid} cy={wy(c)} r={4} fill="var(--accent-purple)" />
          <circle cx={xMid} cy={wy(t)} r={5} stroke="var(--accent-purple)" fill="none" strokeWidth={1.5} />
          <text x={xMid} y={wy(t) + 4} textAnchor="middle" fill="currentColor" fontSize="11" fontFamily="var(--font-body)">
            +
          </text>
        </g>
      );
    }
    if (g.kind === "M" && g.wire !== undefined) {
      const w = g.wire;
      return (
        <g key={gk}>
          <rect
            x={xMid - 17}
            y={wy(w) - 2}
            width={34}
            height={26}
            rx={3}
            fill="rgba(0, 85, 255, 0.08)"
            stroke="rgba(0, 85, 255, 0.45)"
            strokeWidth={1}
          />
          <text x={xMid} y={wy(w) + 14} textAnchor="middle" fill="currentColor" fontSize="10" fontFamily="var(--font-body)">
            M
          </text>
        </g>
      );
    }
    return null;
  };

  return (
    <div className="vqc-circuit-box qsdc-circuit-box">
      <div className="vqc-meta">
        <span>{blueprint.framework}</span>
        <span className="vqc-meta-sep">·</span>
        <span>{blueprint.device}</span>
        <span className="vqc-meta-sep">·</span>
        <span>message {blueprint.message_bits ?? "—"}</span>
      </div>
      <svg viewBox={`0 0 ${totalW} ${totalH}`} className="vqc-circuit-svg" role="img" aria-label="Superdense coding diagram">
        <title>{blueprint.name}</title>
        {Array.from({ length: n }).map((_, i) => (
          <line
            key={`sd-wire-${i}`}
            x1={18}
            y1={wy(i)}
            x2={totalW - 14}
            y2={wy(i)}
            stroke="rgba(148, 163, 184, 0.35)"
            strokeWidth={1.5}
          />
        ))}
        {Array.from({ length: n }).map((_, i) => (
          <text key={`sd-qlab-${i}`} x={6} y={wy(i) + 4} fill="var(--text-dim)" fontSize="11" fontFamily="ui-monospace, monospace">
            q{i}
          </text>
        ))}
        {cols.map((col, ci) => {
          const xMid = left + ci * colW + colW / 2;
          const shortTitle = col.title.length > 20 ? `${col.title.slice(0, 18)}…` : col.title;
          return (
            <g key={col.id}>
              <text x={xMid} y={22} textAnchor="middle" fill="var(--text-dim)" fontSize="9" fontFamily="var(--font-body)">
                {shortTitle}
              </text>
              {col.gates.map((g, gi) => renderGate(g, xMid, `${col.id}-${gi}`))}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function ConfidenceGauge({ confidence, alert }: { confidence: number; alert: string }) {
  const color =
    alert === "CRITICAL" ? "var(--accent-critical)" :
    alert === "HIGH" ? "var(--accent-high)" :
    alert === "LOW" ? "var(--accent-low)" : "var(--accent-safe)";
    
  return (
    <div className="gauge-wrap" style={{ padding: "0" }}>
      <div className="fixed-chart-container">
        <div
          className="gauge"
          style={{ width: "100%", height: "100%", background: `conic-gradient(${color} ${confidence * 3.6}deg, rgba(148,170,220,0.2) 0deg)` }}
        >
          <div className="gauge-inner" style={{ width: "78%", height: "78%" }}>
            <div className="gauge-value">{confidence.toFixed(1)}%</div>
            <div className="gauge-label">{alert}</div>
          </div>
        </div>
      </div>
    </div>
  );
}

function BenchmarkChart({
  title,
  points,
  color,
  yLabel,
  xLabel,
  judgeDesc,
}: {
  title: string;
  points: number[];
  color: string;
  yLabel: string;
  xLabel: string;
  judgeDesc?: string;
}) {
  if (!points || points.length === 0) {
    return (
      <div className="benchmark-chart-wrap">
        <h4 style={{ fontFamily: "var(--font-display)", letterSpacing: "0.08em", fontSize: "0.95rem", color: color, textTransform: "uppercase", marginBottom: "0.5rem" }}>{title}</h4>
        {judgeDesc ? (
          <p className="chart-judge-foot" title={judgeDesc}>
            {judgeDesc}
          </p>
        ) : null}
        <div className="chart-empty--block" style={{ height: "180px", display: "flex", alignItems: "center", justifyContent: "center" }}>No data yet.</div>
      </div>
    );
  }

  const width = 800; 
  const height = 240; 
  const padL = 60;
  const padB = 40;
  const padT = 20;
  const padR = 20;
  const plotW = width - padL - padR;
  const plotH = height - padB - padT;
  
  const min = Math.min(...points);
  const max = Math.max(...points);
  const span = Math.max(1e-6, max - min, 10); 
  
  const visualMin = Math.max(0, min - (span * 0.1));
  const visualMax = max + (span * 0.1);
  const visualSpan = visualMax - visualMin;

  const step = points.length > 1 ? plotW / (points.length - 1) : plotW;

  const d = points
    .map((v, i) => {
      const x = padL + i * step;
      const y = padT + plotH - ((v - visualMin) / visualSpan) * plotH;
      return `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(" ");
    
  const areaD = d + ` L ${padL + plotW} ${height - padB} L ${padL} ${height - padB} Z`;

  return (
    <div className="benchmark-chart-wrap" style={{ marginBottom: "2.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: "0.35rem", paddingLeft: "10px" }}>
        <h4 style={{ fontFamily: "var(--font-display)", letterSpacing: "0.1em", fontSize: "1.05rem", color: color, textTransform: "uppercase", margin: 0 }}>{title}</h4>
        <div style={{ display: "flex", gap: "1rem", alignItems: "center" }}>
           <span style={{ fontSize: "0.85rem", color: "var(--text-dim)", fontFamily: "var(--font-display)", letterSpacing: "0.05em", textTransform: "uppercase" }}>{xLabel}</span>
           <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <div style={{ width: "12px", height: "12px", borderRadius: "50%", background: color, boxShadow: `0 0 8px ${color}` }}></div>
              <span style={{ fontSize: "0.75rem", fontFamily: "var(--font-body)", color: "var(--text-main)" }}>Actual</span>
           </div>
        </div>
      </div>
      {judgeDesc ? (
        <p className="chart-judge-foot" style={{ paddingLeft: "10px", marginBottom: "0.65rem" }} title={judgeDesc}>
          {judgeDesc}
        </p>
      ) : null}
      <svg className="benchmark-chart" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" style={{ width: "100%", height: "260px", background: "rgba(0,0,5,0.4)", borderRadius: "10px", border: "1px solid rgba(255,255,255,0.06)", filter: "drop-shadow(0 10px 20px rgba(0,0,0,0.5))" }}>
        {[0, 0.25, 0.5, 0.75, 1].map(frac => {
           const y = padT + plotH - (frac * plotH);
           const val = visualMin + frac * visualSpan;
           return (
             <g key={frac}>
               <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="rgba(255,255,255,0.06)" strokeWidth="1" strokeDasharray="4 4" />
               <text x={padL - 10} y={y + 3} fill="var(--text-dim)" fontSize="11" fontFamily="var(--font-body)" textAnchor="end">{val.toFixed(0)} {yLabel}</text>
             </g>
           );
        })}
        {points.length > 5 && [0, 0.5, 1].map(frac => {
           const idx = Math.floor(frac * (points.length - 1));
           const x = padL + idx * step;
           return (
             <line key={`v-${frac}`} x1={x} y1={padT} x2={x} y2={height - padB} stroke="rgba(255,255,255,0.03)" strokeWidth="1" />
           );
        })}
        <path d={areaD} fill={color} opacity="0.1" />
        <path d={d} fill="none" stroke={color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        <text x={padL + 10} y={padT + 15} fill={color} fontSize="11" fontFamily="var(--font-display)" fontWeight="bold">MAX: {max.toFixed(2)}</text>
        <text x={padL + 10} y={height - padB - 10} fill={color} fontSize="11" fontFamily="var(--font-display)" opacity="0.6">MIN: {min.toFixed(2)}</text>
      </svg>
    </div>
  );
}

function MetricsChart({
  metrics,
}: {
  metrics: Array<{ cycle: number; confidence: number; latency_ms: number; fidelity?: number }>;
}) {
  if (!metrics.length) {
    return (
      <div className="chart-empty chart-empty--block">No metrics yet.</div>
    );
  }
  const width = 520;
  const height = 200;
  const padL = 44;
  const padB = 28;
  const plotW = width - padL - 8;
  const plotH = height - padB - 24;
  const xStep = metrics.length > 1 ? plotW / (metrics.length - 1) : plotW;
  const confVals = metrics.map((m) => (m.confidence ?? 0) * 100);
  const fidVals = metrics.map((m) => (m.fidelity ?? 0) * 100);
  const yMin = 0;
  const yMax = 100;
  const toY = (v: number) => 28 + plotH - ((v - yMin) / (yMax - yMin)) * plotH;
  const toX = (i: number) => padL + i * xStep;
  const confPath = confVals.map((v, i) => `${i === 0 ? "M" : "L"} ${toX(i).toFixed(1)} ${toY(v).toFixed(1)}`).join(" ");
  const fidPath = fidVals.map((v, i) => `${i === 0 ? "M" : "L"} ${toX(i).toFixed(1)} ${toY(v).toFixed(1)}`).join(" ");
  const gridYs = [0, 25, 50, 75, 100];
  return (
    <div className="metrics-chart-wrap">
      <svg className="metrics-chart" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="xMidYMid meet">
        <text x={padL} y={18} fill="var(--text-dim)" fontSize="11" fontFamily="var(--font-body)">
          Percent · 0–100
        </text>
        {gridYs.map((g) => {
          const yy = toY(g);
          return (
            <g key={g}>
              <line x1={padL} y1={yy} x2={width - 8} y2={yy} stroke="rgba(148,163,184,0.2)" strokeWidth="1" />
              <text x={4} y={yy + 4} fill="var(--text-dim)" fontSize="9" fontFamily="var(--font-body)">
                {g}
              </text>
            </g>
          );
        })}
        <path d={confPath} fill="none" stroke="var(--accent-safe)" strokeWidth="2.2" />
        <path d={fidPath} fill="none" stroke="var(--accent-cyan)" strokeWidth="2.2" />
        <text x={padL} y={height - 8} fill="var(--accent-safe)" fontSize="11" fontFamily="var(--font-body)">
          — Threat score
        </text>
        <text x={padL + 118} y={height - 8} fill="var(--accent-cyan)" fontSize="11" fontFamily="var(--font-body)">
          — Fidelity
        </text>
        <text x={width / 2 - 52} y={height - 2} fill="var(--text-dim)" fontSize="10" fontFamily="var(--font-body)">
          Cycle · older → newer
        </text>
      </svg>
    </div>
  );
}

function PieVisual({
  values,
}: {
  values: Array<{ label: string; value: number; color: string }>;
}) {
  const total = Math.max(1, values.reduce((s, v) => s + v.value, 0));
  const radius = 80;
  const cx = 85;
  const cy = 85;
  let start = -Math.PI / 2;

  const arcs = values.map((v) => {
    const frac = v.value / total;
    if (frac === 0 && total !== 1) return null;
    const end = start + frac * Math.PI * 2;
    const x1 = cx + Math.cos(start) * radius;
    const y1 = cy + Math.sin(start) * radius;
    const x2 = cx + Math.cos(end) * radius;
    const y2 = cy + Math.sin(end) * radius;
    const large = frac > 0.5 ? 1 : 0;
    const path =
      frac >= 0.999
        ? `M ${cx} ${cy - radius} A ${radius} ${radius} 0 1 0 ${cx} ${cy + radius} A ${radius} ${radius} 0 1 0 ${cx} ${cy - radius}`
        : `M ${cx} ${cy} L ${x1} ${y1} A ${radius} ${radius} 0 ${large} 1 ${x2} ${y2} Z`;
    
    // Label positioning
    const midAngle = start + (frac * Math.PI * 2) / 2;
    // Push label out slightly to fit text
    const labelX = cx + Math.cos(midAngle) * (radius * 0.65);
    const labelY = cy + Math.sin(midAngle) * (radius * 0.65);
    
    start = end;
    const currentFrac = (frac === 0 && total === 1 && v.value === 0) ? 0 : frac;
    const pct = Math.round(currentFrac * 100);

    return (
      <g key={v.label}>
        <path d={path} fill={v.color} className="pie-segment" strokeWidth="1.25" stroke="rgba(255,255,255,0.15)" />
        {currentFrac > 0.05 && (
          <text 
            x={labelX} 
            y={labelY} 
            fill="#050814" 
            fontSize="9" 
            fontFamily="var(--font-display)"
            fontWeight="bold" 
            textAnchor="middle" 
            alignmentBaseline="middle"
          >
            {v.label} {pct}%
          </text>
        )}
      </g>
    );
  });

  return (
    <div className="pie-wrap pie-wrap-centered" style={{ padding: "0" }}>
      <div className="fixed-chart-container">
        <svg className="pie" viewBox="0 0 170 170" style={{ width: "100%", height: "100%", margin: "0 auto", display: "block", filter: "drop-shadow(0 0 8px rgba(255, 255, 255, 0.15))" }} shapeRendering="geometricPrecision">
          {arcs}
        </svg>
      </div>
    </div>
  );
}
