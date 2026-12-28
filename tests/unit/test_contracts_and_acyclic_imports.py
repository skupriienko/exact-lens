"""Tier 1 Unit Tests: Contracts, acyclic imports, and McCabe CC <= 10."""

from __future__ import annotations

import ast
from pathlib import Path

from exact_lens.contracts import get_contract, invariant_contract, rule_contract

SRC_DIR = Path(__file__).resolve().parents[2] / "src" / "exact_lens"


def _mccabe_complexity(node: ast.AST) -> int:
    cc = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.ExceptHandler)):
            cc += 1
        elif isinstance(child, ast.BoolOp):
            cc += len(child.values) - 1
        elif isinstance(child, ast.comprehension):
            cc += 1 + len(child.ifs)
        elif isinstance(child, ast.IfExp):
            cc += 1
    return cc


def test_contract_decorators_attach_metadata() -> None:
    @invariant_contract("x == y", rule_id="INV-1")
    def f(x: int) -> int:
        return x

    @rule_contract("RULE-1", display_only=True)
    def g(x: int) -> str:
        return str(x)

    assert f(42) == 42
    assert g(7) == "7"
    spec_f = get_contract(f)
    spec_g = get_contract(g)
    assert spec_f is not None and spec_f.rule_id == "INV-1" and spec_f.kind == "invariant"
    assert spec_g is not None and spec_g.display_only is True and spec_g.kind == "rule"


def test_zero_circular_imports_dimexact_galois_mig() -> None:
    dimexact_tree = ast.parse((SRC_DIR / "dimexact.py").read_text(encoding="utf-8"))
    for node in ast.walk(dimexact_tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert "galois_mig" not in alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert "galois_mig" not in node.module


def test_mccabe_complexity_at_most_10() -> None:
    offenders: list[tuple[str, str, int]] = []
    for py_file in sorted(SRC_DIR.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                cc = _mccabe_complexity(node)
                if cc > 10:
                    offenders.append((py_file.name, node.name, cc))
    assert offenders == []
