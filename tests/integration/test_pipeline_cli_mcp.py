"""Tier 2 Integration Tests: Unified CLI pipeline, MCP self-test, and Rust parity."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from exact_lens.mcp_server import MAX_WIRE_CHARS, _cap_wire_response, handle_request


def test_unified_pipeline_cli_and_no_rust_parity(tmp_path: Path) -> None:
    mig_dir = tmp_path / "mig_001"
    mig_dir.mkdir()
    (mig_dir / "transform.py").write_text(
        "from fractions import Fraction\n"
        "from exact_lens import invariant_contract\n\n"
        "@invariant_contract('exact_cents')\n"
        "def to_cents(dollars: Fraction) -> Fraction:\n"
        "    return dollars * 100\n",
        encoding="utf-8",
    )
    (mig_dir / "upgrade.json").write_text(
        json.dumps(
            {
                "schema": {"id": "int", "amount_cents": "int"},
                "ops": [{"op": "rename", "from": "amount_cents", "to": "total_cents"}],
            }
        ),
        encoding="utf-8",
    )
    (mig_dir / "downgrade.json").write_text(
        json.dumps({"ops": [{"op": "rename", "from": "total_cents", "to": "amount_cents"}]}),
        encoding="utf-8",
    )

    rust_proc = subprocess.run(
        [sys.executable, "-m", "exact_lens.cli", "pipeline", str(mig_dir), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    py_proc = subprocess.run(
        [sys.executable, "-m", "exact_lens.cli", "pipeline", str(mig_dir), "--json", "--no-rust"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert rust_proc.returncode == 0
    assert py_proc.returncode == 0
    rust_out = json.loads(rust_proc.stdout)
    py_out = json.loads(py_proc.stdout)
    assert rust_out["verdict"] == "WHITE_PIPELINE"
    assert py_out["verdict"] == "WHITE_PIPELINE"
    assert rust_out["pipeline_certificate_sha256"] == py_out["pipeline_certificate_sha256"]


def test_mcp_self_test_and_wire_ceiling() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "exact_lens.mcp_server", "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    res = json.loads(proc.stdout)
    assert res["self_test"] == "PASS"
    assert res["tools"] == 7

    big_synth = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "exact_lens_synth_boundary",
                "arguments": {"schema": {f"col_{i}": "text" for i in range(20)}, "count": 64},
            },
        }
    )
    wire = _cap_wire_response(big_synth)
    assert len(wire) <= MAX_WIRE_CHARS
