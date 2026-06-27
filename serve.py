"""
Run the SECUREQ API from the repository root (no need to `cd backend`).

Usage (from repo root):
  python serve.py

Equivalent:
  cd backend && python -m uvicorn api.server:app --reload --host 127.0.0.1 --port 8010
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
_BACKEND = _ROOT / "backend"
if not _BACKEND.is_dir():
    raise SystemExit(f"Expected backend at {_BACKEND}")

# So `import api` works in this process and in uvicorn's reload subprocess
_backend_str = str(_BACKEND)
if _backend_str not in sys.path:
    sys.path.insert(0, _backend_str)
os.environ["PYTHONPATH"] = _backend_str + os.pathsep + os.environ.get("PYTHONPATH", "")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "api.server:app",
        host="127.0.0.1",
        port=8010,
        reload=True,
        reload_dirs=[_backend_str],
    )
