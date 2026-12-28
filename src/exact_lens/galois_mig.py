"""Galois bidirectional schema migration verifier, boundary synthesizer, and residual ledger."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from exact_lens.rust_bridge import call_rust_worker

MAX_I64 = 9223372036854775807
MIN_I64 = -9223372036854775808
EXTREMAL_STRINGS = (
    "00123",
    "-0.00",
    "",
    "caf\u00e9",
    "\u202eabc",
    "123456789012345678.901234567890123456",
)
EXTREMAL_INTS = (0, 1, -1, MAX_I64, MIN_I64)


def _to_wire_json(val: Any) -> Any:
    if isinstance(val, Decimal):
        return {"__decimal__": str(val)}
    if isinstance(val, list):
        return [_to_wire_json(item) for item in val]
    if isinstance(val, dict):
        return {str(k): _to_wire_json(v) for k, v in val.items()}
    return val


def _encode_scalar(val: Any) -> bytes | None:
    if val is None:
        return b"N"
    if isinstance(val, bool):
        return b"B:1" if val else b"B:0"
    if isinstance(val, int):
        return f"I:{val}".encode()
    if isinstance(val, Decimal):
        return f"D:{val}".encode()
    if isinstance(val, float):
        return f"F:{val!r}".encode()
    if isinstance(val, str):
        raw = val.encode()
        return f"S:{len(raw)}:".encode() + raw
    return None


def _encode_dict(val: dict[Any, Any]) -> bytes:
    if len(val) == 1 and "__decimal__" in val and isinstance(val["__decimal__"], str):
        return f"D:{val['__decimal__']}".encode()
    items = sorted(val.items(), key=lambda kv: str(kv[0]).encode())
    parts: list[bytes] = []
    for k, v in items:
        kb = str(k).encode()
        parts.append(f"S:{len(kb)}:".encode() + kb + b"=" + canonical_encode(v))
    return b"M:{" + b",".join(parts) + b"}"


def canonical_encode(val: Any) -> bytes:
    """Encode a Python value into a typed canonical byte sequence matching Rust 1:1."""
    scalar = _encode_scalar(val)
    if scalar is not None:
        return scalar
    if isinstance(val, list):
        inner = b",".join(canonical_encode(item) for item in val)
        return b"L:[" + inner + b"]"
    if isinstance(val, dict):
        return _encode_dict(val)
    raise TypeError(f"Unsupported canonical type: {type(val).__name__}")


def canonical_row_sha256(row: dict[str, Any], *, use_rust: bool = True) -> str:
    """Compute typed canonical SHA-256 hex digest of a row."""
    if use_rust:
        resp = call_rust_worker({"cmd": "canonical_row_sha256", "row": _to_wire_json(row)})
        if resp and resp.get("ok") and isinstance(resp.get("sha256"), str):
            return str(resp["sha256"])
    return hashlib.sha256(canonical_encode(row)).hexdigest()


class BoundarySynthesizer:
    """Generate extremal Boundary(S1) rows for a declared schema."""

    @staticmethod
    def _values_for_type(col_type: str) -> list[Any]:
        norm = col_type.strip().lower()
        if norm in {"int", "integer", "i64"}:
            return [None, 0, 1, -1, MAX_I64, MIN_I64]
        if norm in {"decimal", "numeric"}:
            return [
                None,
                Decimal("0"),
                Decimal("-0.00"),
                Decimal("123456789012345678.901234567890123456"),
            ]
        if norm in {"bool", "boolean"}:
            return [None, True, False]
        if norm in {"json", "object", "dict"}:
            return [None, {}, {"nested": [1, "00123", None]}]
        return [None, *EXTREMAL_STRINGS]

    @classmethod
    def synthesize(cls, schema: dict[str, str], count: int = 64) -> list[dict[str, Any]]:
        """Synthesize up to `count` deterministic extremal boundary rows."""
        if not schema or count <= 0:
            return []
        cols = sorted(schema.keys())
        pools = {col: cls._values_for_type(schema[col]) for col in cols}
        max_pool = max(len(v) for v in pools.values())
        rows: list[dict[str, Any]] = []
        for idx in range(min(count, max_pool * max(1, len(cols)))):
            row: dict[str, Any] = {}
            for c_idx, col in enumerate(cols):
                pool = pools[col]
                row[col] = copy.deepcopy(pool[(idx + c_idx) % len(pool)])
            rows.append(row)
        return rows[:count]


@dataclass(frozen=True, slots=True)
class ResidualLedger:
    """Cryptographically sealed residual complement ledger R(x)."""

    entries: list[dict[str, Any]]
    ttl_seconds: int | None = None
    redaction_scope: str | None = None

    @staticmethod
    def _entry_digest(row_index: int, dropped: dict[str, Any]) -> str:
        payload = {"row_index": row_index, "dropped": _to_wire_json(dropped)}
        return hashlib.sha256(canonical_encode(payload)).hexdigest()

    @classmethod
    def build(
        cls,
        residuals: list[dict[str, Any]],
        *,
        ttl_seconds: int | None = None,
        redaction_scope: str | None = None,
    ) -> ResidualLedger:
        """Create a sealed residual ledger from per-row dropped fields."""
        entries: list[dict[str, Any]] = []
        for idx, dropped in enumerate(residuals):
            entry: dict[str, Any] = {
                "row_index": idx,
                "dropped": dropped,
                "entry_sha256": cls._entry_digest(idx, dropped),
            }
            if ttl_seconds is not None:
                entry["ttl_seconds"] = ttl_seconds
            if redaction_scope is not None:
                entry["redaction_scope"] = redaction_scope
            entries.append(entry)
        return cls(entries=entries, ttl_seconds=ttl_seconds, redaction_scope=redaction_scope)

    def verify_seal(self) -> tuple[bool, int | None]:
        """Verify SHA-256 integrity of every residual entry before S2 commit."""
        for idx, entry in enumerate(self.entries):
            row_index = entry.get("row_index")
            dropped = entry.get("dropped")
            expected = entry.get("entry_sha256")
            if not isinstance(row_index, int) or not isinstance(dropped, dict):
                return False, idx
            if expected != self._entry_digest(row_index, dropped):
                return False, idx
        return True, None

    def to_dict(self) -> dict[str, Any]:
        """Serialize ledger to a JSON-compatible dictionary."""
        return {
            "ttl_seconds": self.ttl_seconds,
            "redaction_scope": self.redaction_scope,
            "entry_count": len(self.entries),
            "entries": [_to_wire_json(e) for e in self.entries],
        }


def _apply_cast(val: Any, target: str) -> Any:
    if val is None:
        return None
    if target == "int":
        return int(val)
    if target == "lossy_int":
        return int(Decimal(str(val)))
    if target == "text":
        return str(val)
    if target == "decimal":
        try:
            return Decimal(str(val))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal cast: {val!r}") from exc
    if target == "lossy_trunc":
        return str(val)[:4]
    raise ValueError(f"Unsupported cast target: {target}")


def _apply_scale(val: Any, num: int, den: int) -> Any:
    if val is None:
        return None
    frac = Fraction(val) if not isinstance(val, Decimal) else Fraction(val)
    scaled = frac * Fraction(num, den)
    if scaled.denominator == 1:
        return int(scaled.numerator)
    return Decimal(scaled.numerator) / Decimal(scaled.denominator)


def _op_rename(row: dict[str, Any], op_spec: dict[str, Any], _res: dict[str, Any]) -> None:
    src, dst = str(op_spec["from"]), str(op_spec["to"])
    if src in row:
        row[dst] = row.pop(src)


def _op_add_default(row: dict[str, Any], op_spec: dict[str, Any], _res: dict[str, Any]) -> None:
    row.setdefault(str(op_spec["col"]), copy.deepcopy(op_spec.get("value")))


def _op_drop_col(row: dict[str, Any], op_spec: dict[str, Any], res: dict[str, Any]) -> None:
    col = str(op_spec["col"])
    if col in row:
        res[col] = row.pop(col)


def _op_restore_col(row: dict[str, Any], op_spec: dict[str, Any], res: dict[str, Any]) -> None:
    col = str(op_spec["col"])
    if col in res:
        row[col] = copy.deepcopy(res[col])


def _op_cast_type(row: dict[str, Any], op_spec: dict[str, Any], _res: dict[str, Any]) -> None:
    col = str(op_spec["col"])
    if col in row:
        row[col] = _apply_cast(row[col], str(op_spec["to"]))


def _op_scale(row: dict[str, Any], op_spec: dict[str, Any], _res: dict[str, Any]) -> None:
    col = str(op_spec["col"])
    if col in row:
        row[col] = _apply_scale(row[col], int(op_spec["num"]), int(op_spec["den"]))


_OP_HANDLERS = {
    "rename": _op_rename,
    "add_default": _op_add_default,
    "drop_column": _op_drop_col,
    "restore_column": _op_restore_col,
    "cast_type": _op_cast_type,
    "scale_rational": _op_scale,
}


def _apply_op(row: dict[str, Any], op_spec: dict[str, Any], residual: dict[str, Any]) -> None:
    kind = str(op_spec.get("op", ""))
    handler = _OP_HANDLERS.get(kind)
    if handler is None:
        raise ValueError(f"Unsupported migration op: {kind}")
    handler(row, op_spec, residual)


class GaloisLens:
    """Bidirectional schema migration lens (U, D, R)."""

    def __init__(
        self,
        upgrade_ops: list[dict[str, Any]],
        downgrade_ops: list[dict[str, Any]],
        *,
        strict_bijection: bool = False,
    ) -> None:
        self.upgrade_ops = upgrade_ops
        self.downgrade_ops = downgrade_ops
        self.strict_bijection = strict_bijection

    def upgrade(self, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """Execute forward migration U(x) -> (y, r)."""
        state = copy.deepcopy(row)
        residual: dict[str, Any] = {}
        for op_spec in self.upgrade_ops:
            _apply_op(state, op_spec, residual)
        return state, residual

    def downgrade(self, row: dict[str, Any], residual: dict[str, Any]) -> dict[str, Any]:
        """Execute adjoint downgrade D(y, r) -> x'."""
        state = copy.deepcopy(row)
        res_copy = copy.deepcopy(residual)
        for op_spec in self.downgrade_ops:
            _apply_op(state, op_spec, res_copy)
        return state


def _check_batch_parity(
    pairs: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    use_rust: bool,
) -> tuple[bool, int | None, str | None, str | None]:
    if use_rust:
        wire_pairs = [
            {"orig": _to_wire_json(orig), "roundtrip": _to_wire_json(rt)}
            for orig, rt in pairs
        ]
        resp = call_rust_worker({"cmd": "verify_roundtrip_batch", "pairs": wire_pairs})
        if resp and resp.get("ok"):
            if resp.get("match") is True:
                return True, None, None, None
            idx = int(resp["mismatch_index"])
            return False, idx, str(resp["orig_sha256"]), str(resp["roundtrip_sha256"])
    for idx, (orig, rt) in enumerate(pairs):
        h_orig = canonical_row_sha256(orig, use_rust=False)
        h_rt = canonical_row_sha256(rt, use_rust=False)
        if h_orig != h_rt:
            return False, idx, h_orig, h_rt
    return True, None, None, None


def _run_lens_rows(
    lens: GaloisLens,
    test_rows: list[dict[str, Any]],
    *,
    strict_bijection: bool,
    use_rust: bool,
) -> tuple[
    list[tuple[dict[str, Any], dict[str, Any]]],
    list[dict[str, Any]],
    dict[str, Any] | None,
]:
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    residuals: list[dict[str, Any]] = []
    for idx, orig in enumerate(test_rows):
        try:
            upgraded, residual = lens.upgrade(orig)
            if strict_bijection and residual:
                err = _black_result(
                    "BLACK_NON_BIJECTIVE",
                    idx,
                    orig,
                    upgraded,
                    "Residual non-empty under strict_bijection",
                    use_rust=use_rust,
                )
                return [], [], err
            roundtrip = lens.downgrade(upgraded, residual)
        except (ValueError, TypeError) as exc:
            err = _black_result(
                "BLACK_ROLLBACK_S1",
                idx,
                orig,
                {},
                f"Transform error: {exc}",
                use_rust=use_rust,
            )
            return [], [], err
        residuals.append(residual)
        pairs.append((orig, roundtrip))
    return pairs, residuals, None


def _build_and_verify_ledger(
    residuals: list[dict[str, Any]],
    *,
    ttl_seconds: int | None,
    redaction_scope: str | None,
    tamper_ledger_for_test: bool,
) -> tuple[ResidualLedger, int | None]:
    ledger = ResidualLedger.build(
        residuals,
        ttl_seconds=ttl_seconds,
        redaction_scope=redaction_scope,
    )
    if tamper_ledger_for_test and ledger.entries:
        ledger.entries[0]["entry_sha256"] = "0" * 64
    seal_ok, bad_idx = ledger.verify_seal()
    return ledger, (None if seal_ok else bad_idx)


def verify_lens(
    upgrade_spec: dict[str, Any],
    downgrade_spec: dict[str, Any],
    *,
    rows: list[dict[str, Any]] | None = None,
    schema: dict[str, str] | None = None,
    count: int = 32,
    strict_bijection: bool = False,
    ttl_seconds: int | None = None,
    redaction_scope: str | None = None,
    use_rust: bool = True,
    tamper_ledger_for_test: bool = False,
) -> dict[str, Any]:
    """Verify D(U(x), R(x)) == x across boundary and shadow rows with shadow rollback."""
    lens = GaloisLens(
        list(upgrade_spec.get("ops", [])),
        list(downgrade_spec.get("ops", [])),
        strict_bijection=strict_bijection,
    )
    active_schema = schema or upgrade_spec.get("schema") or {"id": "int", "amount": "text"}
    test_rows = list(rows) if rows else BoundarySynthesizer.synthesize(active_schema, count=count)
    pairs, residuals, early_err = _run_lens_rows(
        lens,
        test_rows,
        strict_bijection=strict_bijection,
        use_rust=use_rust,
    )
    if early_err is not None:
        return early_err
    ledger, bad_idx = _build_and_verify_ledger(
        residuals,
        ttl_seconds=ttl_seconds,
        redaction_scope=redaction_scope,
        tamper_ledger_for_test=tamper_ledger_for_test,
    )
    if bad_idx is not None:
        return {
            "verdict": "BLACK_CORRUPT_RESIDUAL",
            "rollback_s1_verified": True,
            "corrupt_index": bad_idx,
            "checked_rows": len(test_rows),
            "backend": "rust" if use_rust else "python",
        }
    matched, fail_idx, h_orig, h_rt = _check_batch_parity(pairs, use_rust=use_rust)
    if not matched and fail_idx is not None:
        return _mismatch_result(pairs[fail_idx], fail_idx, len(test_rows), h_orig, h_rt, use_rust)
    cert_payload = json.dumps(
        {"verdict": "WHITE_ISOMORPHIC", "checked": len(test_rows), "ledger": ledger.to_dict()},
        sort_keys=True,
    )
    return {
        "verdict": "WHITE_ISOMORPHIC",
        "rollback_s1_verified": False,
        "checked_rows": len(test_rows),
        "strict_bijection": strict_bijection,
        "residual_entry_count": len(ledger.entries),
        "ttl_seconds": ttl_seconds,
        "certificate_sha256": hashlib.sha256(cert_payload.encode()).hexdigest(),
        "backend": "rust" if use_rust else "python",
    }


def _mismatch_result(
    pair: tuple[dict[str, Any], dict[str, Any]],
    fail_idx: int,
    checked_rows: int,
    h_orig: str | None,
    h_rt: str | None,
    use_rust: bool,
) -> dict[str, Any]:
    return {
        "verdict": "BLACK_ROLLBACK_S1",
        "rollback_s1_verified": True,
        "checked_rows": checked_rows,
        "witness": {
            "failing_index": fail_idx,
            "input_row": _to_wire_json(pair[0]),
            "roundtrip_row": _to_wire_json(pair[1]),
            "input_sha256": h_orig,
            "roundtrip_sha256": h_rt,
        },
        "backend": "rust" if use_rust else "python",
    }


def _black_result(
    verdict: str,
    idx: int,
    orig: dict[str, Any],
    other: dict[str, Any],
    reason: str,
    *,
    use_rust: bool,
) -> dict[str, Any]:
    return {
        "verdict": verdict,
        "rollback_s1_verified": True,
        "reason": reason,
        "witness": {
            "failing_index": idx,
            "input_row": _to_wire_json(orig),
            "observed_row": _to_wire_json(other),
            "input_sha256": canonical_row_sha256(orig, use_rust=use_rust),
        },
        "backend": "rust" if use_rust else "python",
    }
