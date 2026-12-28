# exact-lens

[![Version: 0.1.0](https://img.shields.io/badge/version-0.1.0-blue.svg)](pyproject.toml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Dependencies: Zero](https://img.shields.io/badge/dependencies-0%20(pure%20stdlib)-10b981.svg)](#installation)
[![Rust: Safe Core](https://img.shields.io/badge/rust-%23!%5Bforbid(unsafe__code)%5D-orange.svg)](docs/ARCHITECTURE.md)
[![Types: Mypy Strict](https://img.shields.io/badge/types-mypy%20strict-blue.svg)](pyproject.toml)

## About

`exact-lens` is a zero-dependency Python 3.10+ and Pure Safe Rust (`#![forbid(unsafe_code)]`) static verifier for exact rational/SI dimensional homogeneity and lossless bidirectional schema migrations.

- **Mathematical Invariants**: `ULP drift = 0` over an 8-dimensional `Z^8` SI + Currency exponent lattice, and lossless Galois lens round-trip `D(U(x), R(x)) = x` with cryptographically sealed residual complement `R(x)`.
- **Core Modules**:
  - `GREEN` (`dimexact`): Exact `Z^8` dimensional and checked `i128` / `Fraction` rational prover with AST float/division auditing.
  - `BLUE` (`galois_mig`): Bidirectional Galois schema migration compiler, extremal `Boundary(S1)` generator, and canonical SHA-256 ledger.
  - **Shared Infrastructure**: `contracts` (`@invariant_contract`, `@rule_contract`), `pipeline`, `mcp_server` (7-tool Stdio MCP), `rust_bridge`, and `exact-lens-worker` (Pure Safe Rust).
- **Topics**: `deterministic`, `formal-verification`, `static-analysis`, `dimensional-analysis`, `rational-arithmetic`, `galois-connection`, `schema-migration`, `python`, `rust`, `zero-dependency`, `mcp`, `model-context-protocol`.

**`exact-lens`** is a zero-dependency Python `3.10+` and Pure Safe Rust (`#![forbid(unsafe_code)]`) static verifier combining exact `Z^8` SI + Currency dimensional homogeneity (`ULP drift = 0`) with lossless bidirectional Galois schema migrations (`D(U(x), R(x)) = x`), cryptographically sealed residual complements, automatic shadow rollback, and a 7-tool Stdio MCP server (`exact-lens-mcp`).

---

## The Problem: Silent Float Drift & Lossy Schema Rollbacks

Financial, scientific, and data-migration pipelines fail silently in two linked ways:

1. **Floating-point & dimensional corruption:** IEEE-754 `float` literals, bare `/` division, and unit mismatches (`m` added to `s`, cents added to dollars) introduce silent rounding drift and Mars-Climate-Orbiter-style bugs that pass basic unit tests.
2. **Irreversible schema downgrades:** Forward migration `U` drops leading zeros (`'00123' -> 123`), flattens negative zero (`'-0.00'`), truncates 18-digit `Decimal` values, or discards fields without recording a residual complement `R(x)`, turning emergency rollback `D(U(x))` into permanent data loss.

```text
  Migration Package / Python Source (AST + Records)
        |
        +--> GREEN (dimexact): Exact Z^8 (L, M, T, I, Theta, N, J, Currency)
        |      |-- Rejects float literals, float() coercions, bare / division
        |      |-- Checked i128 rationals (OVERFLOW_BLACK fail-closed) <-> Fraction
        |
        +--> BLUE (galois_mig): Bidirectional Galois Lens (U, D, R)
        |      |-- Extremal Boundary(S1) synth ('00123', '-0.00', MAX_I64, BiDi)
        |      |-- Typed canonical SHA-256 residual complement R(x)
        |      |-- Proves D(U(x), R(x)) == x identically in Rust & Python
        |
        v
  PASS (ULP drift = 0, lossless rollback)  |  FAIL (exact violation / counterexample)
```

---

## Quickstart

Bind exactness or invertibility invariants directly to Python functions using `@invariant_contract` and `@rule_contract`:

```python
from fractions import Fraction
from exact_lens import invariant_contract

@invariant_contract("dim_homogeneity and ulp_drift == 0")
def settle_invoice(subtotal: Fraction, tax_rate: Fraction) -> Fraction:
    return subtotal + subtotal * tax_rate
```

Run the CLI verification suite:

```bash
exact-lens doctor --json
exact-lens eval-exact "a / b" --units '{"a":{"value":"10","unit":"m"},"b":{"value":"2","unit":"s"}}' --json
exact-lens audit-ast src/ --json
exact-lens pipeline examples/migration --json
exact-lens-mcp --self-test
```

---

## Installation

`exact-lens` requires Python `>= 3.10` with **zero third-party runtime dependencies** (`dependencies = []`).

```bash
# Editable install with dev verification tools
pip install -e ".[dev]"

# Optional Pure Safe Rust worker build (#![forbid(unsafe_code)])
cargo build --release --manifest-path rust/Cargo.toml
```

When `exact-lens-worker` is built, `rust_bridge` dispatches hot-path checked `i128` rational arithmetic and typed canonical SHA-256 hashing over Stdio with bit-identical `--no-rust` Python `Fraction` fallback.

---

## CLI & Stdio MCP Reference

`exact-lens` provides deterministic CLI subcommands and a 7-tool JSON-RPC 2.0 Stdio MCP server (`exact-lens-mcp`, `4 MiB` stdin guard, `8000`-char wire cap):

| Surface | Command / Tool | Purpose |
| :--- | :--- | :--- |
| **CLI Doctor** | `exact-lens doctor --json` | Verify Python/Rust worker health and backend status |
| **CLI Eval** | `exact-lens eval-exact "<expr>" --units '<json>' --json` | Exact `Z^8` dimensional & rational evaluation (`ULP drift = 0`) |
| **CLI AST Audit** | `exact-lens audit-ast <path> [--strict-audit] --json` | Reject `float` literals, `float()`, and bare `/` division |
| **CLI Pipeline** | `exact-lens pipeline <migration_dir> --json` | Run static AST audit followed by Galois lens round-trip check |
| **MCP Server** | `exact-lens-mcp` (`--self-test`) | 7 JSON-RPC 2.0 tools over Stdio (`4 MiB` in / `8000c` out) |

Key capabilities preserved across both Python and Rust backends:

- **Exact `Z^8` Dimensional Lattice (`dimexact`):** Tracks `(L, M, T, I, Theta, N, J, Currency)` exponents with checked `i128` rationals and deterministic `OVERFLOW_BLACK` fail-closed handling.
- **Bidirectional Galois Schema Verifier (`galois_mig`):** Compiles `(U, D, R)`, synthesizes extremal `Boundary(S1)` records (`'00123'`, `'-0.00'`, `None`, `''`, `MAX_I64`, `MIN_I64`, 18-digit `Decimal`, UTF-8/BiDi), and seals residual complement ledgers `R(x)` with optional `ttl_seconds` and `redaction_scope`.
- **Display-Only Escape Hatch:** Supports `display_only=True` formatting exceptions unless `--strict-audit` is enabled.

---

## Competitive Comparison Matrix

| Dimension | `exact-lens` (`v0.1.0`) | `Pint` | `astropy.units` | Rust `uom` | `Frink` | `Cambria` | `Alembic` / `Atlas` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Exact `Z^8` SI + Currency** | **Yes** (checked `i128`/`Fraction`) | Runtime `float` | Runtime `float` | Compile-time `f32`/`f64` | Exact/arb-prec | No | No |
| **Zero-Float AST Audit** | **Yes** (`audit-ast`) | No | No | Type system | Language-level | No | No |
| **Bidirectional Schema Lens** | **Yes** (`D(U(x), R(x)) = x`) | No | No | No | No | **Yes** (JSON graph) | Imperative UP/DOWN |
| **Sealed Residual Ledger `R(x)`** | **Yes** (typed SHA-256) | No | No | No | No | No | No |
| **Extremal `Boundary(S1)` Synth** | **Yes** (auto-generated) | No | No | No | No | No | No |
| **Zero-Dep Py + Safe Rust** | **Yes** (`forbid(unsafe_code)`) | Python | NumPy/Astropy | Rust only | JVM | JS/TS | Python / Go |
| **Native 7-Tool Stdio MCP** | **Yes** (`4 MiB` / `8000c`) | No | No | No | No | No | No |

See [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md) for deep-dive profiles and verified primary citations.

---

## When NOT to Use `exact-lens`

Choose a specialized tool instead of `exact-lens` when your primary requirement lies outside exact rational dimensions or invertible schema lenses:

- **Vectorized NumPy/SciPy array physics or astronomical equivalencies:** Use **`astropy.units`** or **`Pint`**.
- **Zero-cost compile-time SI checking inside pure-Rust firmware/robotics:** Use **`uom`** (`iliekturtles/uom`).
- **Interactive historical/obscure unit lookup and equation solving:** Use **`Frink`**.
- **In-place SQL DDL execution against live PostgreSQL/MySQL databases:** Use **`Alembic`** or **`Atlas`**.
- **Local-first CRDT peer-to-peer JSON translation graphs in TypeScript:** Use Ink & Switch **`Cambria`**.

---

## Architecture & Verification

- [Architecture & Formal Specification](docs/ARCHITECTURE.md) — `GREEN`/`BLUE` module topology, `Z^8` lattice, Galois lens invariants, Rust/Python parity, wire bounds, and AIAG-VDA FMEA.
- [Competitive Research](docs/COMPETITIVE_RESEARCH.md) — Comparison against `Pint`, `astropy.units`, `uom`, `Frink`, `Boomerang`, `Cambria`, `Alembic`, and `Atlas`.

```bash
pytest -q
ruff check src tests
mypy --strict src/exact_lens
exact-lens-mcp --self-test
```

## License

Apache-2.0. See [LICENSE](LICENSE).
