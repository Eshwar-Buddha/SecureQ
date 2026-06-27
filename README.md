# SECUREQ

**Multi-agent quantum security stack** — Quantum ML threat detection (PennyLane VQC), post-quantum encryption (Kyber + AES-GCM), and quantum secure direct communication (superdense coding), with a React dashboard and FastAPI backend.

## Repository layout (for demos / judges)

```text
Quantum hackathon/
├── backend/                 # Python: agents, API, quantum, crypto, training
│   ├── agents/              # Orchestrator, QML, PQC, QSDC, Monitor
│   ├── api/server.py        # FastAPI (dashboard + cycle endpoints)
│   ├── core/                # Config, logging, message bus, state
│   ├── quantum/             # VQC, Bell pairs, superdense coding, noise
│   ├── crypto/              # Kyber, AES-GCM, key management
│   ├── data/                # NSL-KDD loading & features
│   ├── scripts/             # Evaluation & maintenance utilities
│   ├── tests/               # pytest suite
│   ├── main.py              # CLI pipeline
│   ├── train.py             # VQC / hybrid training
│   ├── requirements.txt
│   └── setup.py
├── frontend/                # React + Vite dashboard (proxies /api in dev)
├── dataset/                 # NSL-KDD files (read-only for training)
├── models/                  # Saved weights & hybrid pickles
├── logs/                    # Runtime logs
├── exports/                 # Optional benchmark / eval outputs
├── docs/                    # Extra documentation
├── docker-compose.yml       # api + web (nginx proxies /api → FastAPI)
├── Dockerfile.backend
├── Dockerfile.frontend
├── walkthrough.md           # Step-by-step run order
└── README.md
```

## Quick start

```bash
# Python (from repo root)
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r backend/requirements.txt

# Train models (writes to models/ at repo root)
cd backend
python train.py --epochs 10 --benchmark
cd ..

# API (port 8010 — Vite proxies /api here in dev)
# From repo root (recommended):
python serve.py
# Or from backend/:
# cd backend && python -m uvicorn api.server:app --reload --host 127.0.0.1 --port 8010

# Dashboard (separate terminal, from repo root)
cd frontend && npm install && npm run dev
```

Open `http://127.0.0.1:5173`. The Vite dev server proxies `/api/*` to `http://127.0.0.1:8010`, so you do not need CORS tweaks for local demos.

### Docker

```bash
docker compose up --build
```

- API: `http://127.0.0.1:8010`
- Web (nginx + static build): `http://127.0.0.1:8080` — browser calls `/api/...` on the same origin; nginx forwards to the API container.

### Environment knobs (optional)

| Variable | Effect |
|----------|--------|
| `QUANTUMSHIELD_VQC_ONLY` | `1` = VQC-only inference (no RF/QSVM fusion) |
| `QUANTUMSHIELD_QSDC_SHOTS` | QSDC simulator shots (default 512; lower = faster cycles) |

## Testing

```bash
python -m pytest backend/tests -q
```

## Alert levels (QML confidence → label)

| Confidence | Alert | Bits |
|------------|-------|------|
| 0.0 – 0.3 | SAFE | 00 |
| 0.3 – 0.6 | LOW | 01 |
| 0.6 – 0.9 | HIGH | 10 |
| 0.9 – 1.0 | CRITICAL | 11 |
