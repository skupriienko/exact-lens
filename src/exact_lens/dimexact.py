"""Static Z^8 dimensional algebra and exact rational/decimal AST prover."""

from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

from exact_lens.rust_bridge import call_rust_worker

DIM_NAMES = ("L", "M", "T", "I", "Theta", "N", "J", "Currency")

UNIT_VECTORS: dict[str, tuple[int, ...]] = {
    "1": (0, 0, 0, 0, 0, 0, 0, 0),
    "dimensionless": (0, 0, 0, 0, 0, 0, 0, 0),
    "m": (1, 0, 0, 0, 0, 0, 0, 0),
    "kg": (0, 1, 0, 0, 0, 0, 0, 0),
    "s": (0, 0, 1, 0, 0, 0, 0, 0),
    "A": (0, 0, 0, 1, 0, 0, 0, 0),
    "K": (0, 0, 0, 0, 1, 0, 0, 0),
    "mol": (0, 0, 0, 0, 0, 1, 0, 0),
    "cd": (0, 0, 0, 0, 0, 0, 1, 0),
    "USD": (0, 0, 0, 0, 0, 0, 0, 1),
    "EUR": (0, 0, 0, 0, 0, 0, 0, 2),
    "GBP": (0, 0, 0, 0, 0, 0, 0, 3),
    "UAH": (0, 0, 0, 0, 0, 0, 0, 4),
    "m2": (2, 0, 0, 0, 0, 0, 0, 0),
    "m3": (3, 0, 0, 0, 0, 0, 0, 0),
    "mps": (1, 0, -1, 0, 0, 0, 0, 0),
    "Hz": (0, 0, -1, 0, 0, 0, 0, 0),
    "N": (1, 1, -2, 0, 0, 0, 0, 0),
    "J": (2, 1, -2, 0, 0, 0, 0, 0),
    "W": (2, 1, -3, 0, 0, 0, 0, 0),
    "Pa": (-1, 1, -2, 0, 0, 0, 0, 0),
    "V": (2, 1, -3, -1, 0, 0, 0, 0),
}

I128_MIN = -(1 << 127)
I128_MAX = (1 << 127) - 1
DISPLAY_FUNCS = frozenset({"print", "format", "round", "str", "repr"})
CONTRACT_DECORATORS = frozenset({"invariant_contract", "rule_contract"})


class ExactPrecisionError(ValueError):
    """Raised when an operation violates exactness or dimensional homogeneity."""


class DimensionMismatchError(ExactPrecisionError):
    """Raised when adding or subtracting quantities with unequal dimensions."""


@dataclass(frozen=True, slots=True)
class DimVector:
    """8-dimensional SI + Currency exponent vector forming an abelian group."""

    exponents: tuple[int, int, int, int, int, int, int, int] = (0, 0, 0, 0, 0, 0, 0, 0)

    def __post_init__(self) -> None:
        if len(self.exponents) != 8:
            raise ValueError("DimVector must have exactly 8 integer exponents")

    def __add__(self, other: DimVector) -> DimVector:
        return DimVector(
            (
                self.exponents[0] + other.exponents[0],
                self.exponents[1] + other.exponents[1],
                self.exponents[2] + other.exponents[2],
                self.exponents[3] + other.exponents[3],
                self.exponents[4] + other.exponents[4],
                self.exponents[5] + other.exponents[5],
                self.exponents[6] + other.exponents[6],
                self.exponents[7] + other.exponents[7],
            )
        )

    def __sub__(self, other: DimVector) -> DimVector:
        return DimVector(
            (
                self.exponents[0] - other.exponents[0],
                self.exponents[1] - other.exponents[1],
                self.exponents[2] - other.exponents[2],
                self.exponents[3] - other.exponents[3],
                self.exponents[4] - other.exponents[4],
                self.exponents[5] - other.exponents[5],
                self.exponents[6] - other.exponents[6],
                self.exponents[7] - other.exponents[7],
            )
        )

    def scale(self, power: int) -> DimVector:
        """Scale all exponents by an integer power."""
        return DimVector(
            (
                self.exponents[0] * power,
                self.exponents[1] * power,
                self.exponents[2] * power,
                self.exponents[3] * power,
                self.exponents[4] * power,
                self.exponents[5] * power,
                self.exponents[6] * power,
                self.exponents[7] * power,
            )
        )

    def to_list(self) -> list[int]:
        """Return exponents as a JSON-serializable list of ints."""
        return list(self.exponents)


ZERO_DIM = DimVector()


def parse_unit(spec: str | list[int] | tuple[int, ...]) -> DimVector:
    """Parse a unit name, compound unit expression, or 8-element exponent vector."""
    if isinstance(spec, (list, tuple)):
        if len(spec) != 8:
            raise ValueError("Unit vector must have length 8")
        return DimVector(
            (
                int(spec[0]),
                int(spec[1]),
                int(spec[2]),
                int(spec[3]),
                int(spec[4]),
                int(spec[5]),
                int(spec[6]),
                int(spec[7]),
            )
        )
    text = spec.strip()
    if text in UNIT_VECTORS:
        vec = UNIT_VECTORS[text]
        return DimVector((vec[0], vec[1], vec[2], vec[3], vec[4], vec[5], vec[6], vec[7]))
    return _parse_compound_unit(text)


def _parse_compound_unit(text: str) -> DimVector:
    parts = text.split("/")
    if len(parts) > 2:
        raise ValueError(f"Unsupported unit expression: {text}")
    acc = _parse_unit_product(parts[0])
    if len(parts) == 2:
        acc = acc - _parse_unit_product(parts[1])
    return acc


def _parse_unit_product(expr: str) -> DimVector:
    acc = ZERO_DIM
    for factor in expr.split("*"):
        token = factor.strip()
        if not token:
            raise ValueError(f"Empty unit factor in: {expr}")
        base, power = _split_unit_power(token)
        if base not in UNIT_VECTORS:
            raise ValueError(f"Unknown unit symbol: {base}")
        vec = UNIT_VECTORS[base]
        acc = acc + DimVector(
            (vec[0], vec[1], vec[2], vec[3], vec[4], vec[5], vec[6], vec[7])
        ).scale(power)
    return acc


def _split_unit_power(token: str) -> tuple[str, int]:
    if "^" not in token:
        return token, 1
    base, exp_str = token.split("^", 1)
    return base.strip(), int(exp_str.strip())


@dataclass(frozen=True, slots=True)
class ExactQuantity:
    """Exact rational quantity paired with an 8-dimensional unit vector."""

    value: Fraction
    dim: DimVector = ZERO_DIM

    @classmethod
    def from_exact(
        cls,
        raw: int | str | Decimal | Fraction,
        unit: str | DimVector = ZERO_DIM,
    ) -> ExactQuantity:
        """Construct an ExactQuantity while strictly rejecting IEEE-754 floats."""
        if isinstance(raw, float):
            raise TypeError("IEEE-754 float is forbidden in ExactQuantity")
        if isinstance(raw, bool):
            raise TypeError("bool is not a valid ExactQuantity")
        frac = raw if isinstance(raw, Fraction) else Fraction(raw)
        dim = unit if isinstance(unit, DimVector) else parse_unit(unit)
        return cls(value=frac, dim=dim)

    def __add__(self, other: ExactQuantity) -> ExactQuantity:
        if self.dim != other.dim:
            raise DimensionMismatchError(
                f"Cannot add {self.dim.exponents} and {other.dim.exponents}"
            )
        return ExactQuantity(self.value + other.value, self.dim)

    def __sub__(self, other: ExactQuantity) -> ExactQuantity:
        if self.dim != other.dim:
            raise DimensionMismatchError(
                f"Cannot subtract {self.dim.exponents} and {other.dim.exponents}"
            )
        return ExactQuantity(self.value - other.value, self.dim)

    def __mul__(self, other: ExactQuantity) -> ExactQuantity:
        return ExactQuantity(self.value * other.value, self.dim + other.dim)

    def div(self, other: ExactQuantity) -> ExactQuantity:
        """Exact rational division with dimensional exponent subtraction."""
        if other.value == 0:
            raise ZeroDivisionError("Division by zero in ExactQuantity")
        return ExactQuantity(self.value / other.value, self.dim - other.dim)

    def __truediv__(self, other: ExactQuantity) -> ExactQuantity:
        return self.div(other)

    def __pow__(self, exponent: int) -> ExactQuantity:
        if isinstance(exponent, float):
            raise TypeError("Float exponent is forbidden in ExactQuantity")
        if exponent == 0:
            return ExactQuantity(Fraction(1), ZERO_DIM)
        return ExactQuantity(self.value**exponent, self.dim.scale(exponent))


def _fits_i128(val: int) -> bool:
    return I128_MIN <= val <= I128_MAX


def _rust_binary_op(op: str, lhs: ExactQuantity, rhs: ExactQuantity) -> ExactQuantity | None:
    if not (
        _fits_i128(lhs.value.numerator)
        and _fits_i128(lhs.value.denominator)
        and _fits_i128(rhs.value.numerator)
        and _fits_i128(rhs.value.denominator)
    ):
        return None
    resp = call_rust_worker(
        {
            "cmd": "eval_exact_rational",
            "op": op,
            "lhs": {
                "num": lhs.value.numerator,
                "den": lhs.value.denominator,
                "dim": lhs.dim.to_list(),
            },
            "rhs": {
                "num": rhs.value.numerator,
                "den": rhs.value.denominator,
                "dim": rhs.dim.to_list(),
            },
        }
    )
    if resp is None:
        return None
    if not resp.get("ok"):
        code = str(resp.get("error", "RUST_ERROR"))
        if code == "DIMENSION_MISMATCH":
            raise DimensionMismatchError(code)
        raise ExactPrecisionError(code)
    num = int(str(resp["num"]))
    den = int(str(resp["den"]))
    dim = parse_unit([int(x) for x in resp["dim"]])
    return ExactQuantity(Fraction(num, den), dim)


def _apply_binop(
    op_node: ast.operator,
    lhs: ExactQuantity,
    rhs: ExactQuantity,
    *,
    use_rust: bool,
) -> ExactQuantity:
    op_map: dict[type[ast.operator], str] = {
        ast.Add: "add",
        ast.Sub: "sub",
        ast.Mult: "mul",
        ast.Div: "div",
    }
    if isinstance(op_node, ast.Pow):
        if rhs.dim != ZERO_DIM or rhs.value.denominator != 1:
            raise ExactPrecisionError("Exponent must be dimensionless integer")
        return lhs ** int(rhs.value.numerator)
    op_name = op_map.get(type(op_node))
    if op_name is None:
        raise ExactPrecisionError(f"Unsupported operator: {type(op_node).__name__}")
    if use_rust:
        rust_res = _rust_binary_op(op_name, lhs, rhs)
        if rust_res is not None:
            return rust_res
    if op_name == "add":
        return lhs + rhs
    if op_name == "sub":
        return lhs - rhs
    if op_name == "mul":
        return lhs * rhs
    return lhs.div(rhs)


def _resolve_var(name: str, units: dict[str, Any]) -> ExactQuantity:
    if name not in units:
        raise ExactPrecisionError(f"Unknown variable or unit symbol: {name}")
    spec = units[name]
    if isinstance(spec, dict):
        raw_val = spec.get("value", 1)
        raw_unit = spec.get("unit", "1")
        return ExactQuantity.from_exact(raw_val, parse_unit(raw_unit))
    return ExactQuantity.from_exact(1, parse_unit(spec))


def _eval_constant(node: ast.Constant) -> ExactQuantity:
    if isinstance(node.value, float):
        raise ExactPrecisionError("IEEE-754 float literal is forbidden")
    if isinstance(node.value, int) and not isinstance(node.value, bool):
        return ExactQuantity(Fraction(node.value), ZERO_DIM)
    raise ExactPrecisionError(f"Unsupported constant type: {type(node.value).__name__}")


def _eval_unary(node: ast.UnaryOp, units: dict[str, Any], *, use_rust: bool) -> ExactQuantity:
    val = _eval_ast_node(node.operand, units, use_rust=use_rust)
    if isinstance(node.op, ast.USub):
        return ExactQuantity(-val.value, val.dim)
    if isinstance(node.op, ast.UAdd):
        return val
    raise ExactPrecisionError(f"Unsupported unary op: {type(node.op).__name__}")


def _eval_ast_node(node: ast.AST, units: dict[str, Any], *, use_rust: bool) -> ExactQuantity:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, units, use_rust=use_rust)
    if isinstance(node, ast.Constant):
        return _eval_constant(node)
    if isinstance(node, ast.Name):
        return _resolve_var(node.id, units)
    if isinstance(node, ast.UnaryOp):
        return _eval_unary(node, units, use_rust=use_rust)
    if isinstance(node, ast.BinOp):
        lhs = _eval_ast_node(node.left, units, use_rust=use_rust)
        rhs = _eval_ast_node(node.right, units, use_rust=use_rust)
        return _apply_binop(node.op, lhs, rhs, use_rust=use_rust)
    raise ExactPrecisionError(f"Unsupported AST node: {type(node).__name__}")


def eval_exact_expr(
    expr: str,
    units: dict[str, Any] | None = None,
    *,
    use_rust: bool = True,
) -> dict[str, Any]:
    """Evaluate an arithmetic expression over ExactQuantity with zero ULP drift."""
    unit_map = units or {}
    try:
        tree = ast.parse(expr, mode="eval")
        qty = _eval_ast_node(tree, unit_map, use_rust=use_rust)
    except (SyntaxError, ExactPrecisionError, ZeroDivisionError, ValueError, TypeError) as exc:
        return {
            "verdict": "BLACK",
            "ulp_drift": 0,
            "error": str(exc),
            "expr": expr,
            "backend": "rust" if use_rust else "python",
        }
    return {
        "verdict": "WHITE",
        "ulp_drift": 0,
        "num": str(qty.value.numerator),
        "den": str(qty.value.denominator),
        "dim": qty.dim.to_list(),
        "expr": expr,
        "backend": "rust" if use_rust else "python",
    }


def _extract_contract_flags(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[bool, bool]:
    is_contracted = False
    display_only = False
    for dec in func_node.decorator_list:
        name = _decorator_name(dec)
        if name in CONTRACT_DECORATORS:
            is_contracted = True
            if isinstance(dec, ast.Call) and _has_true_kw(dec, "display_only"):
                display_only = True
    return is_contracted, display_only


def _decorator_name(dec: ast.expr) -> str:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Name):
        return target.id
    if isinstance(target, ast.Attribute):
        return target.attr
    return ""


def _has_true_kw(call: ast.Call, kw_name: str) -> bool:
    for kw in call.keywords:
        if kw.arg == kw_name and isinstance(kw.value, ast.Constant):
            return kw.value.value is True
    return False


class _AstAuditor(ast.NodeVisitor):
    """Static AST visitor detecting IEEE-754 drift and unsafe division."""

    def __init__(self, *, strict_audit: bool) -> None:
        self.strict_audit = strict_audit
        self.findings: list[dict[str, Any]] = []
        self._in_contract = False
        self._display_only = False
        self._display_depth = 0

    def _add(self, node: ast.AST, rule_id: str, message: str) -> None:
        self.findings.append(
            {
                "rule_id": rule_id,
                "line": getattr(node, "lineno", 0),
                "col": getattr(node, "col_offset", 0),
                "message": message,
            }
        )

    def _allow_display(self) -> bool:
        if self.strict_audit:
            return False
        return self._display_only or self._display_depth > 0

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_func(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_func(node)

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        prev_c, prev_d = self._in_contract, self._display_only
        in_c, disp = _extract_contract_flags(node)
        self._in_contract = prev_c or in_c
        self._display_only = prev_d or disp
        self.generic_visit(node)
        self._in_contract, self._display_only = prev_c, prev_d

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, float) and not self._allow_display():
            self._add(node, "DIM-001", "Implicit IEEE-754 float literal forbidden")

    def visit_Call(self, node: ast.Call) -> None:
        func_name = _decorator_name(node.func)
        if func_name == "float" and not self._allow_display():
            self._add(node, "DIM-002", "Explicit float() coercion forbidden")
        if func_name in DISPLAY_FUNCS and not self.strict_audit:
            self._display_depth += 1
            self.generic_visit(node)
            self._display_depth -= 1
            return
        self.generic_visit(node)

    def visit_FormattedValue(self, node: ast.FormattedValue) -> None:
        if not self.strict_audit and node.format_spec is not None:
            self._display_depth += 1
            self.generic_visit(node)
            self._display_depth -= 1
            return
        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if (
            isinstance(node.op, ast.Div)
            and self._in_contract
            and not self._allow_display()
            and not _is_exact_div_operand(node.left)
            and not _is_exact_div_operand(node.right)
        ):
            self._add(node, "DIM-003", "Bare '/' division produces IEEE-754 float; use Fraction")
        self.generic_visit(node)


def _is_exact_div_operand(node: ast.expr) -> bool:
    if isinstance(node, ast.Call):
        return _decorator_name(node.func) in {"Fraction", "Decimal", "ExactQuantity"}
    return False


def audit_ast_source(
    source: str,
    filename: str = "<string>",
    *,
    strict_audit: bool = False,
) -> dict[str, Any]:
    """Audit Python source code for IEEE-754 float drift and bare division."""
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as exc:
        return {
            "verdict": "BLACK",
            "filename": filename,
            "findings": [{"rule_id": "DIM-SYNTAX", "line": exc.lineno or 0, "message": str(exc)}],
            "strict_audit": strict_audit,
        }
    auditor = _AstAuditor(strict_audit=strict_audit)
    auditor.visit(tree)
    verdict = "WHITE" if not auditor.findings else "BLACK"
    payload = json.dumps(
        {"filename": filename, "verdict": verdict, "findings": auditor.findings},
        sort_keys=True,
    )
    cert_sha256 = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return {
        "verdict": verdict,
        "filename": filename,
        "finding_count": len(auditor.findings),
        "findings": auditor.findings,
        "strict_audit": strict_audit,
        "certificate_sha256": cert_sha256,
    }


def audit_ast_path(path: Path, *, strict_audit: bool = False) -> dict[str, Any]:
    """Audit a Python file or directory of Python files."""
    if path.is_file():
        return audit_ast_source(
            path.read_text(encoding="utf-8"),
            str(path),
            strict_audit=strict_audit,
        )
    py_files = sorted(path.rglob("*.py"))
    all_findings: list[dict[str, Any]] = []
    file_reports: list[dict[str, Any]] = []
    for py_file in py_files:
        rep = audit_ast_source(
            py_file.read_text(encoding="utf-8"),
            str(py_file),
            strict_audit=strict_audit,
        )
        file_reports.append(rep)
        for item in rep["findings"]:
            all_findings.append({"file": str(py_file), **item})
    verdict = "WHITE" if not all_findings else "BLACK"
    payload = json.dumps({"verdict": verdict, "findings": all_findings}, sort_keys=True)
    return {
        "verdict": verdict,
        "files_scanned": len(py_files),
        "finding_count": len(all_findings),
        "findings": all_findings,
        "strict_audit": strict_audit,
        "certificate_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }
