"""Bounded subprocess bridge for the Pure Safe Rust exact-lens-worker."""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

MAX_PAYLOAD_BYTES = 4_194_304


def find_worker_binary() -> Path | None:
    """Locate the compiled exact-lens-worker binary if available."""
    pkg_dir = Path(__file__).resolve().parent
    bundled = pkg_dir / "_bin" / "exact-lens-worker"
    if bundled.is_file() and os.access(bundled, os.X_OK):
        return bundled
    repo_release = pkg_dir.parent.parent / "rust" / "target" / "release" / "exact-lens-worker"
    if repo_release.is_file() and os.access(repo_release, os.X_OK):
        return repo_release
    on_path = shutil.which("exact-lens-worker")
    return Path(on_path) if on_path else None


def call_rust_worker(
    payload: dict[str, Any],
    *,
    timeout: float = 10.0,
) -> dict[str, Any] | None:
    """Invoke exact-lens-worker with bounded stdin, shell=False, and explicit timeout."""
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    raw_bytes = (encoded + "\n").encode("utf-8")
    if len(raw_bytes) > MAX_PAYLOAD_BYTES:
        raise ValueError(f"Payload exceeds {MAX_PAYLOAD_BYTES} byte limit")
    worker = find_worker_binary()
    if worker is None:
        return None
    proc = subprocess.run(
        [str(worker)],
        input=encoded + "\n",
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )  # nosec B603
    if proc.returncode != 0:
        return None
    line = (proc.stdout or "").strip().splitlines()
    if not line:
        return None
    parsed = json.loads(line[0])
    if not isinstance(parsed, dict):
        return None
    return parsed


def check_worker_health(*, timeout: float = 5.0) -> dict[str, Any]:
    """Check whether the Rust worker binary is present and responsive."""
    worker = find_worker_binary()
    if worker is None:
        return {"available": False, "path": None, "pong": False}
    try:
        resp = call_rust_worker({"cmd": "ping"}, timeout=timeout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"available": False, "path": str(worker), "pong": False}
    return {
        "available": bool(resp and resp.get("ok")),
        "path": str(worker),
        "pong": bool(resp and resp.get("pong")),
    }
