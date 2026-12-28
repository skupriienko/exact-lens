"""Tier 2 Integration Tests: SCI-R001 falsification experiments for dimexact and galois_mig."""

from __future__ import annotations

from exact_lens.dimexact import audit_ast_source
from exact_lens.galois_mig import verify_lens


def test_sci_r001_dimexact_recall_and_fpr() -> None:
    # 50 float-drift + 50 bare-div / float() defects => 100 injected defects
    defects: list[str] = []
    for i in range(50):
        defects.append(
            f"from exact_lens import invariant_contract\n"
            f"@invariant_contract('exact')\n"
            f"def f_{i}(x):\n    return x + 0.{i % 9 + 1}\n"
        )
        defects.append(
            f"from exact_lens import invariant_contract\n"
            f"@invariant_contract('exact')\n"
            f"def g_{i}(a, b):\n    return a / b\n"
        )
    detected = sum(1 for src in defects if audit_ast_source(src)["verdict"] == "BLACK")
    recall = detected / len(defects)
    assert recall >= 0.95

    # 100 clean modules (including display_only formatting)
    clean_modules = [
        "from fractions import Fraction\n"
        "from exact_lens import invariant_contract, rule_contract\n"
        "@invariant_contract('exact')\n"
        f"def clean_{i}(a: Fraction, b: Fraction) -> Fraction:\n"
        f"    return a + b * {i + 1}\n"
        "@rule_contract('DISPLAY', display_only=True)\n"
        f"def fmt_{i}(x: int) -> str:\n"
        "    return f'{x:.2f}'\n"
        for i in range(100)
    ]
    false_positives = sum(1 for src in clean_modules if audit_ast_source(src)["verdict"] == "BLACK")
    fpr = false_positives / len(clean_modules)
    assert fpr <= 0.03


def test_sci_r001_galois_lossy_detection_and_zero_false_white() -> None:
    # 60 intentionally lossy migrations (truncation, precision loss, un-restored drop)
    lossy_cases = [
        (
            {"ops": [{"op": "cast_type", "col": "code", "to": "lossy_trunc"}]},
            {"ops": []},
            [{"id": i, "code": f"long_code_{i}"}],
        )
        for i in range(20)
    ] + [
        (
            {"ops": [{"op": "cast_type", "col": "val", "to": "lossy_int"}]},
            {"ops": [{"op": "cast_type", "col": "val", "to": "text"}]},
            [{"id": i, "val": f"{i}.75"}],
        )
        for i in range(20)
    ] + [
        (
            {"ops": [{"op": "drop_column", "col": "note"}]},
            {"ops": []},
            [{"id": i, "note": f"note_{i}"}],
        )
        for i in range(20)
    ]

    false_white = 0
    detected = 0
    for up, down, rows in lossy_cases:
        res = verify_lens(up, down, rows=rows)
        if res["verdict"] == "WHITE_ISOMORPHIC":
            false_white += 1
        else:
            detected += 1
    assert false_white == 0
    assert (detected / len(lossy_cases)) >= 0.98
