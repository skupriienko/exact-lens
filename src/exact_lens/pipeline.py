"""Unified GREEN <-> BLUE composed migration exactness pipeline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from exact_lens.dimexact import audit_ast_path
from exact_lens.galois_mig import verify_lens


def _load_optional_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _load_lens_inputs(migration_dir: Path) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    up = _load_optional_json(migration_dir / "upgrade.json")
    down = _load_optional_json(migration_dir / "downgrade.json")
    return (
        up if isinstance(up, dict) else None,
        down if isinstance(down, dict) else None,
    )


def _backend_name(use_rust: bool) -> str:
    return "rust" if use_rust else "python"


def run_migration_pipeline(
    migration_dir: Path,
    *,
    strict_bijection: bool = False,
    strict_audit: bool = False,
    use_rust: bool = True,
) -> dict[str, Any]:
    """Compose static AST precision audit (BLUE) with Galois lens round-trip check (GREEN)."""
    backend = _backend_name(use_rust)
    if not migration_dir.is_dir():
        return {
            "verdict": "BLACK_INVALID_DIR",
            "error": f"Migration directory does not exist: {migration_dir}",
        }
    ast_report = audit_ast_path(migration_dir, strict_audit=strict_audit)
    if ast_report["verdict"] != "WHITE":
        return {
            "verdict": "BLACK_AST_DRIFT",
            "stage": "dimexact_ast",
            "ast_report": ast_report,
            "backend": backend,
        }
    upgrade_spec, downgrade_spec = _load_lens_inputs(migration_dir)
    if upgrade_spec is None or downgrade_spec is None:
        return {
            "verdict": "BLACK_MISSING_LENS_SPEC",
            "stage": "galois_mig",
            "ast_report": ast_report,
            "error": "Expected upgrade.json and downgrade.json in migration_dir",
        }
    schema = _load_optional_json(migration_dir / "schema.json")
    rows = _load_optional_json(migration_dir / "shadow_rows.json")
    lens_report = verify_lens(
        upgrade_spec,
        downgrade_spec,
        rows=rows if isinstance(rows, list) else None,
        schema=schema if isinstance(schema, dict) else None,
        strict_bijection=strict_bijection,
        use_rust=use_rust,
    )
    if lens_report["verdict"] != "WHITE_ISOMORPHIC":
        return {
            "verdict": str(lens_report["verdict"]),
            "stage": "galois_mig",
            "ast_report": ast_report,
            "lens_report": lens_report,
            "backend": backend,
        }
    combined = json.dumps(
        {
            "ast_cert": ast_report["certificate_sha256"],
            "lens_cert": lens_report["certificate_sha256"],
        },
        sort_keys=True,
    )
    return {
        "verdict": "WHITE_PIPELINE",
        "ast_report": ast_report,
        "lens_report": lens_report,
        "pipeline_certificate_sha256": hashlib.sha256(combined.encode()).hexdigest(),
        "backend": backend,
    }
