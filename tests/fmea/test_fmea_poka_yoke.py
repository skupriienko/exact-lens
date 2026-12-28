"""Tier 5 FMEA Poka-Yoke Tests (FMEA-335-01..03 and FMEA-336-01..03)."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from exact_lens.dimexact import audit_ast_source, eval_exact_expr
from exact_lens.galois_mig import BoundarySynthesizer, canonical_row_sha256, verify_lens


def test_i128_coprime_overflow_fails_closed_with_parity() -> None:
    big_prime_a = (1 << 126) + 1
    big_prime_b = (1 << 126) + 3
    units = {
        "a": {"value": str(Fraction(1, big_prime_a)), "unit": "1"},
        "b": {"value": str(Fraction(1, big_prime_b)), "unit": "1"},
    }
    res_rust = eval_exact_expr("a + b", units, use_rust=True)
    assert res_rust["verdict"] == "BLACK"
    assert "OVERFLOW_BLACK" in res_rust["error"]

    res_py = eval_exact_expr("a + b", units, use_rust=False)
    assert res_py["verdict"] == "WHITE"
    expected = Fraction(1, big_prime_a) + Fraction(1, big_prime_b)
    assert res_py["num"] == str(expected.numerator)
    assert res_py["den"] == str(expected.denominator)


def test_ast_rejects_bare_int_truediv_inside_tagged_fn() -> None:
    src = """
from exact_lens import invariant_contract

@invariant_contract("zero_ulp_drift")
def ratio(a: int, b: int) -> object:
    return a / b
"""
    rep = audit_ast_source(src)
    assert rep["verdict"] == "BLACK"
    assert rep["findings"][0]["rule_id"] == "DIM-003"


def test_display_only_formatting_allowed_unless_strict_audit() -> None:
    src = """
from exact_lens import rule_contract

@rule_contract("UI-FMT", display_only=True)
def format_price(cents: int) -> str:
    return f"{cents / 100:.2f}"
"""
    assert audit_ast_source(src, strict_audit=False)["verdict"] == "WHITE"
    assert audit_ast_source(src, strict_audit=True)["verdict"] == "BLACK"


def test_canonical_row_hash_distinguishes_int_decimal_str_null() -> None:
    h_int = canonical_row_sha256({"v": 1})
    h_str = canonical_row_sha256({"v": "1"})
    h_dec = canonical_row_sha256({"v": Decimal("1.0")})
    h_null = canonical_row_sha256({"v": None})
    h_bool = canonical_row_sha256({"v": True})
    hashes = {h_int, h_str, h_dec, h_null, h_bool}
    assert len(hashes) == 5


def test_boundary_synth_catches_leading_zero_and_null_coercion() -> None:
    rows = BoundarySynthesizer.synthesize({"code": "text", "amount": "decimal"}, count=16)
    codes = [r["code"] for r in rows]
    assert "00123" in codes
    assert None in codes

    up = {"schema": {"code": "text"}, "ops": [{"op": "cast_type", "col": "code", "to": "int"}]}
    down = {"ops": [{"op": "cast_type", "col": "code", "to": "text"}]}
    res = verify_lens(up, down, schema={"code": "text"}, count=12)
    assert res["verdict"] == "BLACK_ROLLBACK_S1"
    assert res["rollback_s1_verified"] is True


def test_corrupt_residual_ledger_sha256_blocks_commit() -> None:
    up = {"ops": [{"op": "drop_column", "col": "legacy"}]}
    down = {"ops": [{"op": "restore_column", "col": "legacy"}]}
    res = verify_lens(
        up,
        down,
        rows=[{"id": 1, "legacy": "secret"}],
        tamper_ledger_for_test=True,
    )
    assert res["verdict"] == "BLACK_CORRUPT_RESIDUAL"
    assert res["rollback_s1_verified"] is True
