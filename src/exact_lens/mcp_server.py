"""Stdio JSON-RPC 2.0 MCP server for exact-lens with 7 tools and 8000-char wire cap."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from exact_lens import __version__
from exact_lens.dimexact import audit_ast_source, eval_exact_expr
from exact_lens.galois_mig import BoundarySynthesizer, ResidualLedger, _to_wire_json, verify_lens
from exact_lens.pipeline import run_migration_pipeline
from exact_lens.rust_bridge import MAX_PAYLOAD_BYTES, check_worker_health

MAX_WIRE_CHARS = 8000

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "exact_lens_audit_ast",
        "description": "Audit Python source code for IEEE-754 float drift and bare division.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "filename": {"type": "string"},
                "strict_audit": {"type": "boolean"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "exact_lens_eval_exact",
        "description": "Evaluate exact rational/dimensional expression over Z^8.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expr": {"type": "string"},
                "units": {"type": "object"},
                "use_rust": {"type": "boolean"},
            },
            "required": ["expr"],
        },
    },
    {
        "name": "exact_lens_verify_lens",
        "description": "Verify bidirectional Galois migration lens D(U(x), R(x)) == x.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "upgrade_spec": {"type": "object"},
                "downgrade_spec": {"type": "object"},
                "schema": {"type": "object"},
                "rows": {"type": "array"},
                "strict_bijection": {"type": "boolean"},
                "ttl_seconds": {"type": "integer"},
                "use_rust": {"type": "boolean"},
            },
            "required": ["upgrade_spec", "downgrade_spec"],
        },
    },
    {
        "name": "exact_lens_synth_boundary",
        "description": "Synthesize extremal Boundary(S1) rows for a schema.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "schema": {"type": "object"},
                "count": {"type": "integer"},
            },
            "required": ["schema"],
        },
    },
    {
        "name": "exact_lens_seal_residual",
        "description": "Seal residual complement records with SHA-256 and optional TTL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "residuals": {"type": "array"},
                "ttl_seconds": {"type": "integer"},
                "redaction_scope": {"type": "string"},
            },
            "required": ["residuals"],
        },
    },
    {
        "name": "exact_lens_verify_migration_pipeline",
        "description": "Run unified AST precision audit + Galois lens verification pipeline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "migration_dir": {"type": "string"},
                "strict_bijection": {"type": "boolean"},
                "strict_audit": {"type": "boolean"},
                "use_rust": {"type": "boolean"},
            },
            "required": ["migration_dir"],
        },
    },
    {
        "name": "exact_lens_doctor",
        "description": "Check Python and Pure Safe Rust worker health.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _tool_audit_ast(args: dict[str, Any]) -> dict[str, Any]:
    return audit_ast_source(
        str(args.get("source", "")),
        str(args.get("filename", "<mcp>")),
        strict_audit=bool(args.get("strict_audit", False)),
    )


def _tool_eval_exact(args: dict[str, Any]) -> dict[str, Any]:
    return eval_exact_expr(
        str(args.get("expr", "")),
        args.get("units") or {},
        use_rust=bool(args.get("use_rust", True)),
    )


def _tool_verify_lens(args: dict[str, Any]) -> dict[str, Any]:
    return verify_lens(
        args.get("upgrade_spec") or {},
        args.get("downgrade_spec") or {},
        rows=args.get("rows"),
        schema=args.get("schema"),
        strict_bijection=bool(args.get("strict_bijection", False)),
        ttl_seconds=args.get("ttl_seconds"),
        use_rust=bool(args.get("use_rust", True)),
    )


def _tool_synth_boundary(args: dict[str, Any]) -> dict[str, Any]:
    rows = BoundarySynthesizer.synthesize(
        args.get("schema") or {},
        count=int(args.get("count", 16)),
    )
    return {"verdict": "WHITE", "count": len(rows), "rows": rows}


def _tool_seal_residual(args: dict[str, Any]) -> dict[str, Any]:
    ledger = ResidualLedger.build(
        list(args.get("residuals") or []),
        ttl_seconds=args.get("ttl_seconds"),
        redaction_scope=args.get("redaction_scope"),
    )
    return ledger.to_dict()


def _tool_pipeline(args: dict[str, Any]) -> dict[str, Any]:
    return run_migration_pipeline(
        Path(str(args.get("migration_dir", "."))),
        strict_bijection=bool(args.get("strict_bijection", False)),
        strict_audit=bool(args.get("strict_audit", False)),
        use_rust=bool(args.get("use_rust", True)),
    )


def _tool_doctor(_args: dict[str, Any]) -> dict[str, Any]:
    return {
        "verdict": "OK",
        "version": __version__,
        "rust_worker": check_worker_health(),
    }


_TOOL_HANDLERS = {
    "exact_lens_audit_ast": _tool_audit_ast,
    "exact_lens_eval_exact": _tool_eval_exact,
    "exact_lens_verify_lens": _tool_verify_lens,
    "exact_lens_synth_boundary": _tool_synth_boundary,
    "exact_lens_seal_residual": _tool_seal_residual,
    "exact_lens_verify_migration_pipeline": _tool_pipeline,
    "exact_lens_doctor": _tool_doctor,
}


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise ValueError(f"Unknown tool: {name}")
    return handler(args)


def _cap_wire_response(resp: dict[str, Any]) -> str:
    encoded = json.dumps(_to_wire_json(resp), separators=(",", ":"), ensure_ascii=False)
    if len(encoded) <= MAX_WIRE_CHARS:
        return encoded
    req_id = resp.get("id")
    truncated = {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {
                            "truncated": True,
                            "max_wire_chars": MAX_WIRE_CHARS,
                            "original_chars": len(encoded),
                        }
                    ),
                }
            ]
        },
    }
    return json.dumps(truncated, separators=(",", ":"))


def handle_request(req: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a single JSON-RPC 2.0 MCP request."""
    req_id = req.get("id")
    method = str(req.get("method", ""))
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "exact-lens", "version": __version__},
                "capabilities": {"tools": {}},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_DEFINITIONS}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = str(params.get("name", ""))
        args = params.get("arguments") or {}
        try:
            payload = _call_tool(name, args)
        except (ValueError, TypeError) as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": str(exc)}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": json.dumps(_to_wire_json(payload))}]},
        }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_self_test() -> int:
    """Execute deterministic in-process MCP JSON-RPC 2.0 self-test."""
    init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp["result"]["serverInfo"]["name"] == "exact-lens"
    list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = list_resp["result"]["tools"]
    assert len(tools) == 7
    doc_resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "exact_lens_doctor", "arguments": {}},
        }
    )
    assert len(_cap_wire_response(doc_resp)) <= MAX_WIRE_CHARS
    eval_resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "exact_lens_eval_exact",
                "arguments": {"expr": "a + b", "units": {"a": "m", "b": "m"}},
            },
        }
    )
    body = json.loads(eval_resp["result"]["content"][0]["text"])
    assert body["verdict"] == "WHITE"
    print(json.dumps({"self_test": "PASS", "tools": len(tools), "wire_cap": MAX_WIRE_CHARS}))
    return 0


def serve_stdio() -> int:
    """Read bounded newline-delimited JSON-RPC 2.0 requests from stdin."""
    for raw_line in sys.stdin.buffer:
        if len(raw_line) > MAX_PAYLOAD_BYTES:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Payload exceeds 4 MiB limit"},
            }
            sys.stdout.write(_cap_wire_response(err) + "\n")
            sys.stdout.flush()
            continue
        stripped = raw_line.decode("utf-8", errors="replace").strip()
        if not stripped:
            continue
        try:
            req = json.loads(stripped)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(_cap_wire_response(err) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        sys.stdout.write(_cap_wire_response(resp) + "\n")
        sys.stdout.flush()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """MCP server entrypoint for exact-lens-mcp."""
    parser = argparse.ArgumentParser(prog="exact-lens-mcp")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.self_test:
        return run_self_test()
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
