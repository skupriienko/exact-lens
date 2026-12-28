"""Tier 3 Property Tests: Hypothesis algebraic laws, Rust/Python parity, and Galois round-trip."""

from __future__ import annotations

from fractions import Fraction

from hypothesis import given, settings
from hypothesis import strategies as st

from exact_lens.dimexact import DimVector, ExactQuantity, eval_exact_expr
from exact_lens.galois_mig import canonical_row_sha256, verify_lens

dim_vectors = st.tuples(
    st.integers(-4, 4),
    st.integers(-4, 4),
    st.integers(-4, 4),
    st.integers(-4, 4),
    st.integers(-4, 4),
    st.integers(-4, 4),
    st.integers(-4, 4),
    st.integers(-4, 4),
).map(DimVector)


@given(d1=dim_vectors, d2=dim_vectors, d3=dim_vectors)
def test_z8_commutativity_and_associativity(
    d1: DimVector,
    d2: DimVector,
    d3: DimVector,
) -> None:
    assert d1 + d2 == d2 + d1
    assert (d1 + d2) + d3 == d1 + (d2 + d3)
    assert (d1 + d2) - d2 == d1


@settings(max_examples=25, deadline=None)
@given(
    a=st.integers(-10_000, 10_000),
    b=st.integers(1, 10_000),
    c=st.integers(-10_000, 10_000),
    d=st.integers(1, 10_000),
)
def test_rust_i128_vs_python_fraction_parity(a: int, b: int, c: int, d: int) -> None:
    units = {
        "x": {"value": str(Fraction(a, b)), "unit": "m"},
        "y": {"value": str(Fraction(c, d)), "unit": "m"},
    }
    res_rust = eval_exact_expr("x + y", units, use_rust=True)
    res_py = eval_exact_expr("x + y", units, use_rust=False)
    assert res_rust["verdict"] == res_py["verdict"] == "WHITE"
    assert res_rust["num"] == res_py["num"]
    assert res_rust["den"] == res_py["den"]
    q_sum = ExactQuantity.from_exact(Fraction(a, b), "m") + ExactQuantity.from_exact(
        Fraction(c, d), "m"
    )
    assert str(q_sum.value.numerator) == res_rust["num"]
    assert str(q_sum.value.denominator) == res_rust["den"]


json_scalars = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(-10**9, 10**9),
    st.text(max_size=24),
)


@settings(max_examples=25, deadline=None)
@given(
    row=st.fixed_dictionaries(
        {
            "id": st.integers(0, 10_000),
            "payload": st.dictionaries(st.text(min_size=1, max_size=8), json_scalars, max_size=4),
        }
    )
)
def test_galois_roundtrip_and_canonical_hash_parity(row: dict[str, object]) -> None:
    assert canonical_row_sha256(row, use_rust=True) == canonical_row_sha256(row, use_rust=False)
    up = {"ops": [{"op": "rename", "from": "payload", "to": "data"}]}
    down = {"ops": [{"op": "rename", "from": "data", "to": "payload"}]}
    res = verify_lens(up, down, rows=[row], strict_bijection=True)
    assert res["verdict"] == "WHITE_ISOMORPHIC"
