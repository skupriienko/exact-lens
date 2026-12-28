"""Tier 1 Unit Tests: Z^8 dimensional algebra, exact rational eval, and AST audit."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from exact_lens.dimexact import (
    ZERO_DIM,
    DimensionMismatchError,
    DimVector,
    ExactQuantity,
    audit_ast_source,
    eval_exact_expr,
    parse_unit,
)


def test_z8_abelian_group_laws() -> None:
    m = parse_unit("m")
    s = parse_unit("s")
    kg = parse_unit("kg")
    assert m + ZERO_DIM == m
    assert m + s == s + m
    assert (m + s) + kg == m + (s + kg)
    assert m - m == ZERO_DIM
    assert m.scale(2) == DimVector((2, 0, 0, 0, 0, 0, 0, 0))


def test_exact_quantity_rejects_float_and_mismatch() -> None:
    with pytest.raises(TypeError):
        ExactQuantity.from_exact(0.1, "USD")  # type: ignore[arg-type]

    q_m = ExactQuantity.from_exact(Decimal("1.5"), "m")
    q_s = ExactQuantity.from_exact(2, "s")
    with pytest.raises(DimensionMismatchError):
        _ = q_m + q_s

    vel = q_m / q_s
    assert vel.value == Fraction(3, 4)
    assert vel.dim == parse_unit("m/s")


def test_eval_exact_expr_rust_and_python_parity() -> None:
    units = {"d": {"value": 10, "unit": "m"}, "t": {"value": 4, "unit": "s"}}
    r_rust = eval_exact_expr("d / t", units, use_rust=True)
    r_py = eval_exact_expr("d / t", units, use_rust=False)
    assert r_rust["verdict"] == "WHITE"
    assert r_rust["num"] == r_py["num"] == "5"
    assert r_rust["den"] == r_py["den"] == "2"
    assert r_rust["dim"] == r_py["dim"] == [1, 0, -1, 0, 0, 0, 0, 0]

    bad = eval_exact_expr("0.1 + 0.2", {})
    assert bad["verdict"] == "BLACK"


def test_ast_rejects_float_and_allows_display_only() -> None:
    bad_src = """
from exact_lens import invariant_contract

@invariant_contract("ulp_drift == 0")
def calc(a: int, b: int) -> float:
    return a / b
"""
    rep = audit_ast_source(bad_src)
    assert rep["verdict"] == "BLACK"
    assert any(f["rule_id"] == "DIM-003" for f in rep["findings"])

    disp_src = """
from exact_lens import rule_contract

@rule_contract("DISPLAY", display_only=True)
def fmt(x: int) -> str:
    return f"{x:.2f}" if x > 0 else str(round(1.234, 2))
"""
    assert audit_ast_source(disp_src, strict_audit=False)["verdict"] == "WHITE"
    assert audit_ast_source(disp_src, strict_audit=True)["verdict"] == "BLACK"
