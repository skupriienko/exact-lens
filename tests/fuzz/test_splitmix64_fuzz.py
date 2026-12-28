"""Tier 4 Fuzz Tests: Deterministic SplitMix64 corpus and > 4 MiB payload rejection."""

from __future__ import annotations

import pytest

from exact_lens.dimexact import audit_ast_source
from exact_lens.galois_mig import canonical_row_sha256
from exact_lens.mcp_server import handle_request
from exact_lens.rust_bridge import MAX_PAYLOAD_BYTES, call_rust_worker


def _splitmix64(seed: int) -> tuple[int, int]:
    z = (seed + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF, (seed + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF


def test_splitmix64_fuzz_canonical_and_ast() -> None:
    seed = 0xDEADBEEF12345678
    for idx in range(50):
        val, seed = _splitmix64(seed)
        bidi = "\u202e" if idx % 2 == 0 else "\u202d"
        row = {
            "k": val - (1 << 63),
            "txt": f"{bidi}{val:x}_caf\u00e9",
            "empty": "",
            "null": None,
        }
        assert canonical_row_sha256(row, use_rust=True) == canonical_row_sha256(row, use_rust=False)

        malformed = f"def f_{idx}(:\n  x = {val}"
        rep = audit_ast_source(malformed)
        assert rep["verdict"] == "BLACK"


def test_rejects_over_4mib_payload() -> None:
    oversized = "A" * (MAX_PAYLOAD_BYTES + 128)
    with pytest.raises(ValueError, match="exceeds"):
        call_rust_worker({"cmd": "canonical_row_sha256", "row": {"blob": oversized}})

    resp = handle_request(
        {"jsonrpc": "2.0", "id": 1, "method": "unknown/method", "params": {"blob": "ok"}}
    )
    assert "error" in resp
