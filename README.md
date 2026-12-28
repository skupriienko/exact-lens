# exact-lens

**exact-lens** — Exact Dimensional Arithmetic & Bidirectional Galois Schema Migration Verifier.

## About

`exact-lens` is a zero-dependency Python 3.10+ and Pure Safe Rust (`#![forbid(unsafe_code)]`) static verifier for exact rational/SI dimensional homogeneity and lossless bidirectional schema migrations.

- **Mathematical Invariants**: `ULP drift = 0` over an 8-dimensional `Z^8` SI + Currency exponent lattice, and lossless Galois lens round-trip `D(U(x), R(x)) = x` with cryptographically sealed residual complement `R(x)`.
- **Core Modules**:
  - `GREEN` (`dimexact`): Exact `Z^8` dimensional and checked `i128` / `Fraction` rational prover with AST float/division auditing.
  - `BLUE` (`galois_mig`): Bidirectional Galois schema migration compiler, extremal `Boundary(S1)` generator, and canonical SHA-256 ledger.
  - **Shared Infrastructure**: `contracts` (`@invariant_contract`, `@rule_contract`), `pipeline`, `mcp_server` (7-tool Stdio MCP), `rust_bridge`, and `exact-lens-worker` (Pure Safe Rust).
- **Topics**: `deterministic`, `formal-verification`, `static-analysis`, `dimensional-analysis`, `rational-arithmetic`, `galois-connection`, `schema-migration`, `python`, `rust`, `zero-dependency`, `mcp`, `model-context-protocol`.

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
