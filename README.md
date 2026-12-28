# exact-lens

**exact-lens** — Exact Dimensional Arithmetic & Bidirectional Galois Schema Migration Verifier.

Zero-dependency Python 3.10+ and Pure Safe Rust (`#![forbid(unsafe_code)]`) static prover for exact rational/SI dimensional homogeneity (`ULP drift = 0`) and lossless bidirectional Galois schema migrations `D(U(x), R(x)) = x` with automatic shadow rollback and a 7-tool Stdio MCP server.

## Key Capabilities

- **Exact `Z^8` Dimensional & Rational Prover (`dimexact`)**:
  - Enforces 8-dimensional SI + Currency exponent vectors `(L, M, T, I, Theta, N, J, Currency)`.
  - Rejects IEEE-754 `float` literals, `float()` coercions, and bare `/` division inside `@invariant_contract` / `@rule_contract` functions.
  - Supports `display_only=True` formatting exceptions unless `--strict-audit` is enabled.
  - Checked `i128` rational arithmetic in Pure Safe Rust with deterministic `OVERFLOW_BLACK` fail-closed handling and 1:1 `--no-rust` Python `Fraction` fallback.
- **Bidirectional Galois Schema Migration Verifier (`galois_mig`)**:
  - Compiles forward upgrade `U` and adjoint downgrade `D` into a symmetric lens `(U, D, R)`.
  - Synthesizes extremal `Boundary(S1)` records (`'00123'`, `'-0.00'`, `None`, `''`, `MAX_I64`, `MIN_I64`, 18-digit `Decimal`, UTF-8/BiDi).
  - Typed canonical SHA-256 hashing distinguishing `int`, `Decimal`, `str`, `bool`, and `null` identically in Rust and Python.
  - Cryptographically sealed residual complement ledger `R(x)` with optional `ttl_seconds` and `redaction_scope` metadata.
- **Unified Composed Pipeline & 7-Tool Stdio MCP**:
  - `exact-lens pipeline <migration_dir>` runs static AST precision auditing before executing Galois round-trip verification.
  - `exact-lens-mcp` exposes 7 JSON-RPC 2.0 tools over Stdio with a 4 MiB input guard and 8000-char wire cap.

## Installation

```bash
pip install -e ".[dev]"
```

## Quickstart

```bash
exact-lens doctor --json
exact-lens eval-exact "a / b" --units '{"a":{"value":"10","unit":"m"},"b":{"value":"2","unit":"s"}}' --json
exact-lens audit-ast src/ --json
exact-lens pipeline examples/migration --json
exact-lens-mcp --self-test
```

## Contracts

Bind exactness or invertibility invariants directly to Python functions using `@invariant_contract` and `@rule_contract`:

```python
from fractions import Fraction
from exact_lens import invariant_contract

@invariant_contract("dim_homogeneity and ulp_drift == 0")
def settle_invoice(subtotal: Fraction, tax_rate: Fraction) -> Fraction:
    return subtotal + subtotal * tax_rate
```

## License

Apache-2.0. See [LICENSE](LICENSE).
