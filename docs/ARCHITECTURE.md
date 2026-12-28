# `exact-lens` Architecture (`v0.1.0`)

`exact-lens` is a zero-dependency Python `3.10+` and Pure Safe Rust (`#![forbid(unsafe_code)]`) static prover enforcing two orthogonal mathematical guarantees inside one composed pipeline:

1. **`GREEN` (`dimexact`)**: Exact `Z^8` SI + Currency dimensional homogeneity and zero-float rational arithmetic (`ULP drift = 0`).
2. **`BLUE` (`galois_mig`)**: Lossless bidirectional Galois schema migrations (`D(U(x), R(x)) = x`) backed by a cryptographically sealed residual complement ledger `R(x)` and extremal `Boundary(S1)` record synthesis.

## 1. Dual-Plane Verification Pipeline

```text
  Python Source Trees (src/)       Migration Package (U, D, S1 -> S2)
            |                                    |
            v                                    v
  +-----------------------+           +----------------------------+
  | GREEN: dimexact       |           | BLUE: galois_mig           |
  | - Z^8 exponent vector |           | - Boundary(S1) synth       |
  | - AST float / / audit |           | - Forward U(x) -> (y, R)   |
  | - Checked i128 / Frac |           | - Adjoint D(y, R) -> x'    |
  | - OVERFLOW_BLACK gate |           | - Typed canonical SHA-256  |
  +-----------------------+           +----------------------------+
            |                                    |
            +-----------------+------------------+
                              |
                              v
         Shared Infrastructure (contracts, pipeline, rust_bridge)
         - @invariant_contract / @rule_contract decorators
         - exact-lens-worker (#![forbid(unsafe_code)], Stdio JSON-RPC)
         - --no-rust 1:1 Python Fraction fallback
                              |
                              v
      exact-lens CLI  |  exact-lens-mcp (7 tools, 4 MiB in / 8000c out)
```

## 2. Module Topology (`GREEN`, `BLUE`, Shared & Rust)

| Plane | Component | Key Responsibility | Primary Invariant |
| :--- | :--- | :--- | :--- |
| **`GREEN`** | `dimexact` | Exact `Z^8` dimensional lattice `(L, M, T, I, Theta, N, J, Currency)` & rational evaluator | `ULP drift = 0` |
| **`GREEN`** | AST Float/Div Auditor | Rejects IEEE-754 `float` literals, `float()` coercions, bare `/` division | Zero silent float drift |
| **`BLUE`** | `galois_mig` | Bidirectional Galois schema migration compiler `(U, D, R)` | `D(U(x), R(x)) == x` |
| **`BLUE`** | `Boundary(S1)` Synthesizer | Generates extremal edge-case records (`'00123'`, `'-0.00'`, `None`, `''`, `MAX_I64`, `MIN_I64`, 18-digit `Decimal`, UTF-8/BiDi) | Edge-case completeness |
| **`BLUE`** | Residual Ledger `R(x)` | Typed canonical SHA-256 sealed complement with optional `ttl_seconds` and `redaction_scope` | Lossless rollback |
| **Shared** | `contracts` | `@invariant_contract`, `@rule_contract` function decorators | Declarative enforcement |
| **Shared** | `pipeline` | Runs static AST audit before Galois round-trip verification | Fail-closed composition |
| **Shared** | `mcp_server` (`exact-lens-mcp`) | 7-tool JSON-RPC 2.0 Stdio MCP server | `4 MiB` stdin / `8000c` cap |
| **Shared** | `cli` (`exact-lens`) | `doctor`, `eval-exact`, `audit-ast`, `pipeline` subcommands | Deterministic JSON output |
| **Shared** | `rust_bridge` | Dispatches to `exact-lens-worker` with automatic `--no-rust` fallback | Bit-identical parity |
| **Rust** | `exact-lens-worker` | Pure Safe Rust (`#![forbid(unsafe_code)]`) checked `i128` rationals & canonical SHA-256 | `OVERFLOW_BLACK` on overflow |

## 3. Formal Mathematical Invariants

### 3.1 `Z^8` Dimensional & Rational Lattice (`dimexact`)

Every physical or monetary quantity carries an 8-tuple of integer exponents over the additive abelian group $\mathbb{Z}^8$:

$$\vec{d} = (L, M, T, I, \Theta, N, J, \text{Currency}) \in \mathbb{Z}^8$$

- **Additive homogeneity:** `a + b` and `a - b` succeed if and only if $\vec{d}_a = \vec{d}_b$.
- **Multiplicative algebra:** `a * b` yields $\vec{d}_a + \vec{d}_b$; `a / b` yields $\vec{d}_a - \vec{d}_b$.
- **Zero-ULP arithmetic:** Values are represented as reduced rationals $p / q$ ($q > 0, \gcd(|p|, q) = 1$) using checked `i128` in Rust or arbitrary-precision `fractions.Fraction` in Python. Overflow inside checked `i128` transitions deterministically to `OVERFLOW_BLACK` (fail-closed) rather than silently wrapping.

### 3.2 Bidirectional Galois Schema Lenses (`galois_mig`)

A schema migration between source schema $S_1$ and target schema $S_2$ is modeled as a symmetric lens $(U, D, R)$:

- **Upgrade (`U`):** $U(x) \mapsto (y, r)$ where $y \in S_2$ and $r = R(x)$ is the minimal residual complement capturing information lost during projection (such as stripped leading zeros `'00123'`, sign of `'-0.00'`, or dropped columns).
- **Downgrade (`D`):** $D(y, r) \mapsto x' \in S_1$.
- **PutGet / GetPut Round-Trip Law:** For every record $x \in S_1$ (including all synthesized `Boundary(S1)` records):
  $$D(U(x), R(x)) = x$$
- **Typed Canonical Hashing:** Canonical SHA-256 hashing encodes runtime type tags explicitly so `int`, `Decimal`, `str`, `bool`, and `null` never collide (`1 != "1"`, `1 != true`, `"-0.00" != "0"`).

## 4. AST Precision Auditing Rules

Static AST inspection (`exact-lens audit-ast`) scans Python functions decorated with `@invariant_contract` or `@rule_contract` (or full source trees) for three classes of precision hazard:

1. **IEEE-754 `float` literals** (e.g., `0.1`, `19.99`): Rejected because binary floating point cannot represent base-10 decimals exactly.
2. **`float()` coercions**: Rejected because casting exact `Decimal` or `Fraction` values to `float` silently destroys precision.
3. **Bare `/` division**: Rejected when operands are not verified exact rational/dimensional types.

Formatting helpers explicitly marked `display_only=True` are exempted during normal audits, unless `--strict-audit` is passed.

## 5. Rust-vs-Python Parity & Wire Bounds

- **Crate safety:** `exact-lens-worker` enforces crate-wide `#![forbid(unsafe_code)]` with zero external unsafe FFI bindings.
- **1:1 `--no-rust` parity:** Every operation dispatched via `rust_bridge` has a bit-identical Python fallback using `fractions.Fraction`, `decimal.Decimal`, and `hashlib.sha256`.
- **Wire bounds:** `exact-lens-mcp` enforces a strict `4 MiB` maximum stdin JSON-RPC 2.0 frame guard and an `8,000`-character output wire cap so coding-agent CLI harnesses never silently truncate tool responses.
- **Self-test:** `exact-lens-mcp --self-test` verifies all 7 exposed JSON-RPC 2.0 tools deterministically.

## 6. AIAG-VDA FMEA Controls

| Failure Mode | Potential Effect | Severity | Detection / Control | Mitigation |
| :--- | :--- | :-: | :--- | :--- |
| IEEE-754 `float` rounding drift | Silent 1-cent settlement errors | Critical | `audit-ast` rejects `float` / `float()` / bare `/` | Require `Fraction` / exact `Decimal` |
| Dimensional mismatch (`m + s`) | Corrupt physical/financial calculation | Critical | `Z^8` exponent homogeneity check | Fail closed on $\vec{d}_a \neq \vec{d}_b$ |
| `i128` rational overflow | Silent integer wraparound | Critical | Checked `i128` arithmetic in Rust | Emit deterministic `OVERFLOW_BLACK` |
| Lossy schema downgrade `D(U(x)) != x` | Permanent data loss on rollback | Critical | `galois_mig` round-trip proof + `R(x)` | Store sealed residual complement |
| Untested boundary values (`'00123'`, `'-0.00'`) | Production rollback crash on edge rows | High | Automatic `Boundary(S1)` synthesis | Test all extremal records pre-deploy |
| Type-collision in hash ledger (`1` vs `true`) | False-positive round-trip PASS | High | Typed canonical SHA-256 encoding | Encode explicit JSON/value type tags |
| Unbounded MCP stdin frame | Memory exhaustion / DoS | High | Hard `4 MiB` stdin guard in `mcp_server` | Reject oversized frame cleanly |
| Oversized MCP tool output | Silent truncation in agent harness | Medium | Hard `8,000`-char wire cap | Emit compact structured verdicts |
| Missing `exact-lens-worker` binary | Aborted CLI or MCP call | Low | Automatic `--no-rust` Python fallback | Zero-dependency stdlib execution |
| Residual complement PII retention | Excessive sensitive data stored | High | Optional `ttl_seconds` & `redaction_scope` | Enforce scoped complement retention |

## 7. Operational & Verification Workflow

- Run `exact-lens doctor --json` to confirm backend availability (`rust` vs `python` fallback).
- Run `exact-lens audit-ast src/ --json` in CI/CD before deploying financial or dimensional logic (`--strict-audit` for release branches).
- Run `exact-lens pipeline examples/migration --json` before promoting any schema migration.
- Run `exact-lens-mcp --self-test` to verify the 7-tool Stdio MCP contract.
- Run `pytest -q`, `ruff check src tests`, and `mypy --strict src/exact_lens` prior to tagging releases.

## 8. Extension Boundaries

- Do **not** expand `exact-lens` into a live database DDL runner (use **`Alembic`** or **`Atlas`** for live SQL execution).
- Do **not** add NumPy/SciPy array engines to `dimexact`; keep `dependencies = []` strictly zero-dependency (use **`astropy.units`** or **`Pint`** for large float arrays).
- Keep all Rust code strictly `#![forbid(unsafe_code)]`.
- Preserve exact `D(U(x), R(x)) = x` round-trip laws whenever extending `galois_mig`.
- Maintain strict `4 MiB` stdin and `8,000`-character stdout bounds in `exact-lens-mcp`.
- Never bypass `OVERFLOW_BLACK` on checked `i128` overflow.
- Keep all cold CLI invocations fast and zero-egress (no external network calls).
- Document any new `Boundary(S1)` extremal cases alongside regression tests.
- Preserve typed canonical SHA-256 tags so `int`, `Decimal`, `str`, `bool`, and `null` never collide.
- Keep `display_only=True` explicit and auditable under `--strict-audit`.
- Note that `R(x)` ledgers containing sensitive fields should always specify `ttl_seconds` and `redaction_scope`.
- Verify Python `3.10+` compatibility across Linux, WSL2, and macOS.
