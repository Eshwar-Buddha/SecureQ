# SECUREQ — Pitch deck content for AI slide tools

Use this file with Gamma, Microsoft Copilot, Google Slides + AI, Canva Magic Design, etc.  
**Prompt idea:** “Create a professional hackathon pitch deck from the following outline and diagrams.”

---

## Slide 1 — Title

**SECUREQ**  
*Quantum-aware network defense: detect → escalate → post-quantum crypto → quantum-secure channel*

**Team / institution** · Hackathon [name] · [date]

**One-liner:** End-to-end security pipeline: **pure VQC (PennyLane) for threat scoring**—no classical ML fusion—plus post-quantum cryptography (PQC) and simulated quantum secure direct communication (QSDC) when risk is not SAFE.

---

## Slide 2 — Problem

- **Quantum threat horizon:** Harvest-now–decrypt-later and migration to post-quantum standards are real operational concerns.
- **Classical-only stacks:** Strong on tabular IDS, but not aligned with a **post-quantum + quantum-channel** story for demos and training.
- **Fragmented tools:** Separate ML, crypto, and “quantum demos” rarely sit in **one runnable product** with a clear escalation story.

---

## Slide 3 — Solution (product)

**SECUREQ** is a **multi-agent system** that:

1. **Monitors** network-style traffic (NSL-KDD–style binary classification).
2. **Scores** threats with a **PennyLane VQC only**—pure quantum detector; **no hybrid** classical fusion in this implementation.
3. **Escalates** non-SAFE alerts through **PQC** (Kyber-class KEM + AES-GCM) and **QSDC** (superdense coding simulation).
4. **Verifies** transmitted alert bits vs decoded bits to surface channel issues.
5. **Visualizes** circuits, crypto flow, metrics, and path comparison (monitor-only vs escalation) in a **React + FastAPI** dashboard.

---

## Slide 4 — Why us / uniqueness

| Angle | What we deliver |
|--------|------------------|
| **Idea** | Not “just a classifier” — a **policy-driven pipeline**: SAFE → monitor; threat → PQC + QSDC. |
| **Quantum** | Real **VQC** training/inference (**quantum-only** detection); **QSDC** circuit + QASM in UI. |
| **PQC** | Post-quantum **envelope** around alert payloads (flow diagram in product). |
| **Proof** | Runnable **API + UI**, live cycles, exports (metrics, benchmark JSON, traces). |

---

## Slide 5 — High-level architecture (for diagram)

Copy the Mermaid block below into [mermaid.live](https://mermaid.live) or ask your AI tool to render it.

```mermaid
flowchart TB
  subgraph Client["Dashboard (React)"]
    UI[Overview · Circuits · Analytics · Reports]
  end

  subgraph API["FastAPI"]
    REST["/api/dashboard · /api/cycle · health"]
  end

  subgraph Orch["Orchestrator"]
    O[Cycle controller · scenarios · strict demo mode]
  end

  subgraph Agents["Agents"]
    QML["QML Agent\nPennyLane VQC only"]
    PQC["PQC Agent\nKyber + AES-GCM"]
    QSDC["QSDC Agent\nSuperdense coding (Qiskit/Aer)"]
    MON["Monitor Agent\nMetrics · last result · path stats"]
  end

  UI --> REST
  REST --> O
  O --> QML
  O --> PQC
  O --> QSDC
  O --> MON
  MON --> REST
```

---

## Slide 6 — Single pipeline cycle (sequence)

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant Q as QML Agent
  participant P as PQC Agent
  participant S as QSDC Agent
  participant M as Monitor

  O->>Q: Detect threat (sample)
  Q-->>O: alert_level, confidence, bits
  alt SAFE
    O->>M: Update dashboard (skip PQC/QSDC)
  else Non-SAFE
    O->>P: Encrypt alert (PQC)
    P-->>O: ciphertext package + flow diagram
    O->>S: Transmit (QSDC)
    S-->>O: fidelity, decoded bits, circuit
    O->>O: Verify bits
    O->>M: Update dashboard (full path)
  end
```

---

## Slide 7 — QML layer (conceptual)

```mermaid
flowchart LR
  subgraph Data["Data"]
    F[NSL-KDD features\n→ 4-qubit embedding]
  end

  subgraph Q["Quantum detector only"]
    VQC[VQC\nangle encode + variational layers + entangle\n→ Pauli readout → probability]
  end

  F --> VQC
  VQC --> Score[Threat score]
  Score --> Alert[SAFE / LOW / HIGH / CRITICAL]
```

**Talking point:** **Detection is pure VQC**—no classical ensemble fused into the score; PQC/QSDC handle protection and send after escalation.

---

## Slide 8 — PQC + QSDC (conceptual)

```mermaid
flowchart TB
  subgraph PQC["PQC — post-quantum envelope"]
    A[Alert payload] --> K[Kyber encaps\nshared secret]
    K --> D[Derive AES key]
    D --> G[AES-GCM encrypt\nnonce + tag]
    G --> OUT[kyber_ct ∥ aes_ct ∥ nonce]
  end

  subgraph QSDC["QSDC — quantum channel (simulated)"]
    B[2-bit alert symbol] --> SD[Superdense encode\nBell pair + gates]
    SD --> SIM[Aer simulator + noise]
    SIM --> DEC[Decode + fidelity]
  end

  OUT --> SD
```

---

## Slide 9 — Tech stack

| Layer | Technology |
|--------|------------|
| **UI** | React, TypeScript, Vite |
| **API** | FastAPI, CORS |
| **QML** | PennyLane, `default.qubit` — **VQC-only** inference path |
| **QSDC** | Qiskit, Aer (simulator + optional noise) |
| **PQC** | Kyber wrapper + AES-GCM (with documented fallback) |
| **Data** | NSL-KDD–style binary split, stratified |

---

## Slide 10 — Demo script (60–90 s)

1. Open **dashboard** → show **pipeline status** and **scenario** (normal / tamper / failure).
2. **Run cycle(s)** → show **SAFE** vs **non-SAFE** and **path comparison** (monitor-only vs escalation).
3. Open **Circuits** → **VQC topology** always; after escalation → **PQC flow** + **QSDC circuit** / QASM.
4. **Reports / export** → benchmark pack for judges.

---

## Slide 11 — Traction / proof

- Live **cycle traces**, **alert history**, **rolling accuracy** (with optional strict demo guard disclosed).
- **Exports:** metrics CSV, benchmark JSON, session report, cycle trace.
- **Reproducibility:** documented seeds and train script for **VQC weights** (quantum-only detection path).

---

## Slide 12 — Roadmap

- Deeper **quantum kernels** or larger **VQC** circuits on hardware.
- **Hardware** or cloud QPU hook for VQC/QSDC.
- Richer **telemetry** and **policy** (SOAR-style playbooks).

---

## Slide 13 — Ask / closing

**What we want:** [Feedback · partners · internship · prize]  
**Contact:** [email / LinkedIn / QR]

**Closing line:** *SECUREQ connects real quantum software building blocks to a story every security team will soon need: post-quantum readiness with measurable, demoable quantum components.*

---

## ASCII architecture (optional slide — paste as monospace)

```
┌─────────────────────────────────────────────────────────────────┐
│                     React dashboard (Vite)                      │
│   Overview · Circuits · Analytics · Reports · Export         │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTPS / REST
┌────────────────────────────▼────────────────────────────────────┐
│                      FastAPI (Python)                          │
│   /api/dashboard  /api/cycle  /api/health  …                 │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                      Orchestrator                              │
│   Single cycle: QML → [PQC → QSDC] if non-SAFE → verify → UI  │
└────────────────────────────┬────────────────────────────────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
┌─────────┐           ┌─────────┐           ┌─────────┐
│ QML     │           │ PQC     │           │ QSDC    │
│ VQC     │           │ Kyber + │           │ Super-  │
│ only    │           │ AES-GCM │           │ dense   │
└─────────┘           └─────────┘           └─────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │ Monitor agent   │
                    │ metrics + traces│
                    └─────────────────┘
```

---

## Suggested prompts for AI slide generators

1. *“Create 12 slides for a university hackathon. Tone: professional, concise. Use a dark cyber theme with teal accents. Include the architecture from the Mermaid diagrams in the appendix.”*

2. *“Turn each `##` section into one slide with a title and 3–5 bullets max.”*

3. *“Add a single slide comparing classical-only IDS vs our quantum-aware pipeline without claiming quantum is always faster.”*

---

*Generated for SECUREQ — align numbers and claims with your live demo and README before presenting.*
