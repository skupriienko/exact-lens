"""Command-line interface for exact-lens."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from exact_lens import __version__
from exact_lens.dimexact import audit_ast_path, eval_exact_expr
from exact_lens.galois_mig import BoundarySynthesizer, _to_wire_json, verify_lens
from exact_lens.pipeline import run_migration_pipeline
from exact_lens.rust_bridge import MAX_PAYLOAD_BYTES, check_worker_health


def _read_bounded_json(path: Path) -> Any:
    raw = path.read_bytes()
    if len(raw) > MAX_PAYLOAD_BYTES:
        raise ValueError(f"Input file {path} exceeds {MAX_PAYLOAD_BYTES} byte limit")
    return json.loads(raw.decode("utf-8"))


def _emit(payload: dict[str, Any], *, as_json: bool) -> int:
    if as_json:
        print(json.dumps(_to_wire_json(payload), sort_keys=True))
    else:
        verdict = payload.get("verdict", "OK")
        print(f"verdict={verdict}")
        print(json.dumps(_to_wire_json(payload), indent=2, sort_keys=True))
    verdict_str = str(payload.get("verdict", "WHITE"))
    return 0 if verdict_str.startswith("WHITE") or verdict_str == "OK" else 2


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for exact-lens."""
    parser = argparse.ArgumentParser(
        prog="exact-lens",
        description="Exact dimensional arithmetic and Galois schema migration verifier.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit-ast", help="Audit Python AST for IEEE-754 drift.")
    p_audit.add_argument("path", type=Path)
    p_audit.add_argument("--strict-audit", action="store_true")
    p_audit.add_argument("--json", action="store_true")
    p_audit.add_argument("--no-rust", action="store_true")

    p_eval = sub.add_parser("eval-exact", help="Evaluate exact dimensional expression.")
    p_eval.add_argument("expr")
    p_eval.add_argument("--units", default="{}")
    p_eval.add_argument("--json", action="store_true")
    p_eval.add_argument("--no-rust", action="store_true")

    p_lens = sub.add_parser("verify-lens", help="Verify Galois schema migration lens.")
    p_lens.add_argument("upgrade_spec", type=Path)
    p_lens.add_argument("downgrade_spec", type=Path)
    p_lens.add_argument("--strict-bijection", action="store_true")
    p_lens.add_argument("--ttl-seconds", type=int, default=None)
    p_lens.add_argument("--json", action="store_true")
    p_lens.add_argument("--no-rust", action="store_true")

    p_synth = sub.add_parser("synth-boundary", help="Synthesize extremal boundary rows.")
    p_synth.add_argument("schema", type=Path)
    p_synth.add_argument("--count", type=int, default=64)
    p_synth.add_argument("--json", action="store_true")

    p_pipe = sub.add_parser("pipeline", help="Run unified AST + Galois migration pipeline.")
    p_pipe.add_argument("migration_dir", type=Path)
    p_pipe.add_argument("--strict-bijection", action="store_true")
    p_pipe.add_argument("--strict-audit", action="store_true")
    p_pipe.add_argument("--json", action="store_true")
    p_pipe.add_argument("--no-rust", action="store_true")

    p_doc = sub.add_parser("doctor", help="Check Python and Safe Rust worker health.")
    p_doc.add_argument("--json", action="store_true")
    return parser


def _dispatch(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "audit-ast":
        return audit_ast_path(args.path, strict_audit=bool(args.strict_audit))
    if args.command == "eval-exact":
        units_arg = args.units
        units_path = Path(units_arg)
        units = (
            _read_bounded_json(units_path)
            if units_path.is_file()
            else json.loads(units_arg)
        )
        return eval_exact_expr(args.expr, units, use_rust=not bool(args.no_rust))
    if args.command == "verify-lens":
        up = _read_bounded_json(args.upgrade_spec)
        down = _read_bounded_json(args.downgrade_spec)
        return verify_lens(
            up,
            down,
            strict_bijection=bool(args.strict_bijection),
            ttl_seconds=args.ttl_seconds,
            use_rust=not bool(args.no_rust),
        )
    if args.command == "synth-boundary":
        schema = _read_bounded_json(args.schema)
        rows = BoundarySynthesizer.synthesize(schema, count=int(args.count))
        return {"verdict": "WHITE", "count": len(rows), "rows": rows}
    if args.command == "pipeline":
        return run_migration_pipeline(
            args.migration_dir,
            strict_bijection=bool(args.strict_bijection),
            strict_audit=bool(args.strict_audit),
            use_rust=not bool(args.no_rust),
        )
    return {
        "verdict": "OK",
        "version": __version__,
        "python": sys.version.split()[0],
        "rust_worker": check_worker_health(),
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for exact-lens."""
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        result = _dispatch(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        err = {"verdict": "BLACK_ERROR", "error": str(exc)}
        return _emit(err, as_json=bool(getattr(args, "json", False)))
    return _emit(result, as_json=bool(getattr(args, "json", False)))


if __name__ == "__main__":
    raise SystemExit(main())
