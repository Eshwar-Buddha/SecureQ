"""
Project cleanup utility for SECUREQ.

Usage:
    python scripts/cleanup_project.py
    python scripts/cleanup_project.py --apply
    python scripts/cleanup_project.py --apply --include-cache
"""
from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path


def is_empty_dir(path: Path) -> bool:
    return path.is_dir() and not any(path.iterdir())


def safe_move(src: Path, dst_dir: Path) -> Path:
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    if dst.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dst = dst_dir / f"{src.name}_{stamp}"
    shutil.move(str(src), str(dst))
    return dst


def collect_targets(root: Path, include_cache: bool) -> tuple[list[Path], list[Path]]:
    # Legacy directories that should not live in the active structure.
    archive_candidates = [
        root / "dashboard",
    ]
    # Empty directory cleanup candidates.
    remove_if_empty = [
        root / "dashboard",
    ]
    if include_cache:
        archive_candidates.extend([
            root / ".pytest_cache",
        ])
        remove_if_empty.extend([
            root / ".pytest_cache",
        ])
    return archive_candidates, remove_if_empty


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean up legacy/empty project folders.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes. Without this flag, script runs in dry-run mode.",
    )
    parser.add_argument(
        "--include-cache",
        action="store_true",
        help="Also process cache folders like .pytest_cache.",
    )
    parser.add_argument(
        "--archive-dir",
        default="archive",
        help="Directory name used to store archived folders.",
    )
    args = parser.parse_args()

    # backend/scripts/ → repository root
    root = Path(__file__).resolve().parents[2]
    archive_root = root / args.archive_dir

    archive_candidates, remove_if_empty = collect_targets(root, args.include_cache)
    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"[cleanup] Mode: {mode}")
    print(f"[cleanup] Project root: {root}")

    for p in archive_candidates:
        if not p.exists():
            continue
        if p.is_dir() and is_empty_dir(p):
            action = "remove-empty-dir"
            print(f"[cleanup] {action}: {p}")
            if args.apply:
                p.rmdir()
            continue
        action = "archive-dir"
        print(f"[cleanup] {action}: {p} -> {archive_root}")
        if args.apply:
            moved = safe_move(p, archive_root)
            print(f"[cleanup] archived-to: {moved}")

    for p in remove_if_empty:
        if p.exists() and is_empty_dir(p):
            print(f"[cleanup] remove-empty-dir: {p}")
            if args.apply:
                p.rmdir()

    print("[cleanup] done")
    if not args.apply:
        print("[cleanup] No changes were made (dry-run). Use --apply to execute.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
