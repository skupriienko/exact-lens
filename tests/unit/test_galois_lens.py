"""Tier 1 Unit Tests: Galois bidirectional lens, residual ledger, and shadow rollback."""

from __future__ import annotations

from exact_lens.galois_mig import canonical_row_sha256, verify_lens


def test_strict_bijection_rename_and_scale() -> None:
    up = {
        "schema": {"id": "int", "price_cents": "int"},
        "ops": [
            {"op": "rename", "from": "price_cents", "to": "amount_cents"},
            {"op": "add_default", "col": "currency", "value": "USD"},
        ],
    }
    down = {
        "ops": [
            {"op": "rename", "from": "amount_cents", "to": "price_cents"},
            {"op": "drop_column", "col": "currency"},
        ]
    }
    res = verify_lens(
        up,
        down,
        rows=[{"id": 1, "price_cents": 2500}, {"id": 2, "price_cents": 0}],
        strict_bijection=True,
    )
    assert res["verdict"] == "WHITE_ISOMORPHIC"
    assert res["strict_bijection"] is True


def test_sealed_residual_vs_strict_bijection() -> None:
    up = {"ops": [{"op": "drop_column", "col": "legacy_note"}]}
    down = {"ops": [{"op": "restore_column", "col": "legacy_note"}]}
    rows = [{"id": 1, "legacy_note": "keep-me"}]

    strict_res = verify_lens(up, down, rows=rows, strict_bijection=True)
    assert strict_res["verdict"] == "BLACK_NON_BIJECTIVE"
    assert strict_res["rollback_s1_verified"] is True

    sealed_res = verify_lens(
        up,
        down,
        rows=rows,
        strict_bijection=False,
        ttl_seconds=3600,
        redaction_scope="pii:note",
    )
    assert sealed_res["verdict"] == "WHITE_ISOMORPHIC"
    assert sealed_res["ttl_seconds"] == 3600
    assert sealed_res["residual_entry_count"] == 1


def test_lossy_migration_triggers_shadow_rollback_with_witness() -> None:
    up = {"ops": [{"op": "cast_type", "col": "code", "to": "lossy_trunc"}]}
    down = {"ops": []}
    rows = [{"id": 1, "code": "abcdef"}]
    s1_hash = canonical_row_sha256(rows[0])
    res = verify_lens(up, down, rows=rows)
    assert res["verdict"] == "BLACK_ROLLBACK_S1"
    assert res["rollback_s1_verified"] is True
    assert res["witness"]["input_sha256"] == s1_hash
