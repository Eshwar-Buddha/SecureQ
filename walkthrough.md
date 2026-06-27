# SECUREQ — run walkthrough (order for judges)

Use this sequence for a clean end-to-end demo: Python backend in `backend/`, React UI in `frontend/`, shared data in `dataset/` and `models/` at the **repository root**.

## Folder layout

```text
Quantum hackathon/
├── backend/              # All Python code (run API & training from here)
│   ├── agents/
│   ├── api/server.py
│   ├── core/
│   ├── crypto/
│   ├── data/
│   ├── quantum/
│   ├── scripts/
│   ├── tests/
│   ├── main.py
│   ├── train.py
│   └── requirements.txt
├── frontend/             # Vite + React (dev server proxies /api → 8010)
├── dataset/              # NSL-KDD files
├── models/               # Trained weights (created by train.py)
├── logs/
├── exports/              # Benchmark / PDF / eval outputs
├── docs/
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.frontend
├── README.md
└── walkthrough.md
```

## 1) Environment

```powershell
# repo root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

## 2) Frontend (once)

```powershell
cd frontend
npm install
cd ..
```

## 3) Optional checks

```powershell
python -m pytest backend/tests -q
cd frontend; npm run build; cd ..
```

## 4) Train (recommended before live demo)

```powershell
cd backend
python train.py --epochs 10 --benchmark
cd ..
```

Artifacts go to `../models/` relative to `backend/` (i.e. repo `models/`).

## 5) Backend API — terminal 1

From **repository root** (so `import api` resolves):

```powershell
python serve.py
```

Or:

```powershell
cd backend
python -m uvicorn api.server:app --reload --host 127.0.0.1 --port 8010
```

Leave this running.

## 6) Dashboard — terminal 2

```powershell
cd frontend
npm run dev
```

Open the URL Vite prints (usually `http://127.0.0.1:5173`).

**Integration:** the dev server proxies `/api/*` to `http://127.0.0.1:8010`, so the UI uses **relative** `/api/...` URLs. You do **not** need to set `VITE_API_BASE` for local development.

For a **custom API URL** (e.g. remote host), set `VITE_API_BASE` before `npm run dev`.

## 7) Demo flow (UI)

1. **Normal** — run single cycle or enable polling / live loop.  
2. **Tamper / Failure** scenarios — run cycles to show escalation paths.  
3. **Export** — benchmark / report files under `exports/` (when using export actions).

Batch runs use fewer QSDC shots by default for speed (`POST /api/cycle/batch`). Single cycles use `QUANTUMSHIELD_QSDC_SHOTS` (default **512**; lower = faster, noisier).

## 8) CLI only (no UI)

```powershell
cd backend
python main.py --cycles 20
python main.py --demo
```

## 9) Docker

```powershell
docker compose up --build
```

- API: `http://127.0.0.1:8010`  
- Web: `http://127.0.0.1:8080` — static build; nginx proxies `/api/` to the API service (same-origin `/api` in the browser).

## 10) Scripts

```powershell
# Evaluation pack → exports/eval
cd backend
python scripts/run_evaluation.py --output ../exports/eval --epochs 12

# Optional cleanup (dry-run first)
python scripts/cleanup_project.py
python scripts/cleanup_project.py --apply
```

## 11) Troubleshooting

| Issue | What to check |
|-------|----------------|
| Frontend “Backend unavailable” | API running on **8010**, started from `backend/` |
| CORS in dev | Should not occur; Vite proxies `/api`. If you open the built `index.html` without a server, use Docker or `npm run preview` with a proxy |
| Slow cycles | Lower `QUANTUMSHIELD_QSDC_SHOTS` or use batch mode with default `qsdc_shots: 128` |
