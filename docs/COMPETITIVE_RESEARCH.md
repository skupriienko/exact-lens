# Competitive Research: `exact-lens` vs Dimensional Analyzers & Schema Lens Tools (2025–2026)

## 1. Executive Summary

`exact-lens` (`v0.1.0`) is a zero-dependency Python `3.10+` and Pure Safe Rust (`#![forbid(unsafe_code)]`) static verifier uniting two traditionally disconnected verification domains: **exact `Z^8` SI + Currency dimensional rational arithmetic (`dimexact`, `ULP drift = 0`)** and **lossless bidirectional Galois schema migrations (`galois_mig`, `D(U(x), R(x)) = x`)** with cryptographically sealed residual complements `R(x)`, automatic `Boundary(S1)` edge-case synthesis, and a 7-tool Stdio MCP server (`exact-lens-mcp`).

Existing tools solve only one half of this problem—and with different safety trade-offs. Python dimensional libraries (**`Pint`**, **`astropy.units`**) wrap runtime floating-point values (`float` / NumPy arrays) and cannot prove zero-ULP exactness or verify schema rollbacks. Rust's **`uom`** delivers zero-cost compile-time SI checking but stays inside Rust and uses `f32`/`f64`. **`Frink`** offers exact dimensional solving inside a standalone JVM language. Meanwhile, bidirectional lens theory (**`Boomerang`**, POPL 2005) and local-first schema lenses (**`Cambria`**, Ink & Switch) address JSON/tree invertibility, while **`Alembic`** and **`Atlas`** execute imperative/declarative SQL DDL without proving lossless round-trips or sealing residual complements.

## 2. Key Research Findings

1. **Runtime Python unit libraries default to floating-point arithmetic (`Pint`, `astropy.units`):** Both wrap values in runtime `Quantity` objects optimized for NumPy arrays and scientific computing, leaving IEEE-754 `float` drift unchallenged unless manually replaced with `Decimal`/`Fraction` — [Pint](https://github.com/hgrecco/pint), [astropy.units](https://docs.astropy.org/en/stable/units/).
2. **Compile-time Rust dimensional typing (`uom`) guarantees zero runtime cost:** Encoding SI base dimensions into Rust's type system via `typenum` eliminates unit mismatch bugs at compile time with zero overhead, yet focuses on raw `f32`/`f64` primitives rather than checked `i128` rationals, Currency dimensions, or Python AST auditing — [uom](https://docs.rs/uom/).
3. **Standalone dimensional languages (`Frink`) excel at equation solving:** Created by Alan Eliasen, `Frink` treats units as first-class algebraic entities with an expansive unit database including historical and financial units, though its standalone JVM runtime limits drop-in CI/MCP adoption inside Python/Rust stacks — [Frink](https://frinklang.org/).
4. **Bidirectional lens combinators formalize the view-update problem (`Boomerang`, POPL 2005):** Foster, Greenwald, Moore, Pierce, and Schmitt established the foundational GetPut/PutGet round-trip laws for bidirectional tree transformations — [DOI:10.1145/1040305.1040325](https://doi.org/10.1145/1040305.1040325).
5. **Local-first schema lenses enable multi-version collaboration (`Cambria`):** Ink & Switch's `Cambria` composes bidirectional JSON lenses into a translation graph so clients running different schema versions read and write shared data dynamically on the fly — [Ink & Switch Cambria](https://www.inkandswitch.com/cambria/), [GitHub](https://github.com/inkandswitch/cambria).
6. **Relational migration tools (`Alembic`, `Atlas`) execute physical DDL without mathematical invertibility proofs:** `Alembic` manages sequential SQLAlchemy `upgrade`/`downgrade` scripts, and `Atlas` provides declarative schema-as-code planning and destructive-change linting—neither synthesizes extremal `Boundary(S1)` records or seals residual complements `R(x)` — [Alembic](https://alembic.sqlalchemy.org/), [Atlas](https://atlasgo.io/).
7. **Typed canonical hashing prevents silent JSON coercion collisions:** Treating `1`, `"1"`, `true`, `"-0.00"`, and `null` distinctly in SHA-256 residual ledgers prevents false-positive rollback proofs that plague untyped JSON diffs.

## 3. Competitor Profiles

### `Pint` (`hgrecco/pint`)
Python's most flexible runtime dimensional-analysis library. Text-based unit registries make custom units, temperature offsets, logarithmic units, and NumPy array wrapping effortless. Strictly superior for general scientific Python and interactive notebooks, but incurs runtime lookup overhead and does not audit ASTs for `float` literals or verify schema migrations.

### `astropy.units`
The scientific standard for astronomy and astrophysics pipelines in Python. Tightly integrated with NumPy, Dask, and tables, with unique **physical equivalencies** (e.g., wavelength $\leftrightarrow$ frequency). Overkill for financial/ledger arithmetic and lacks bidirectional schema migration proofs.

### `uom` (`iliekturtles/uom`, Rust)
Type-level dimensional analysis crate for Rust using `typenum`. Catches unit mismatches at compile time with zero runtime overhead—ideal for robotics, avionics, and embedded firmware. Requires trait/macro boilerplate for non-SI base dimensions (such as Currency) and does not provide Python AST auditing or Galois schema verification.

### `Frink`
A specialized JVM-based programming language where every variable carries physical dimensions and equations can be solved backward for unknown units. Unmatched unit-conversion database, though its standalone language ecosystem makes it unsuitable as a zero-dependency Python/Rust CI library or MCP server.

### `Boomerang` (Foster et al., POPL 2005)
The seminal academic language for bidirectional tree lenses (`DOI:10.1145/1040305.1040325`). Formalized the exact mathematical laws underlying lossless round-trip transformations, inspiring `exact-lens`'s `galois_mig` `(U, D, R)` lens compiler.

### `Cambria` (Ink & Switch)
Experimental JavaScript/TypeScript library translating JSON documents dynamically across a graph of schema versions using bidirectional lenses. Optimized for decentralized/CRDT local-first sync rather than CI/CD pre-flight verification with sealed residual complement ledgers `R(x)`.

### `Alembic` & `Atlas`
Industry-standard database migration engines: `Alembic` drives sequential Python/SQLAlchemy `upgrade`/`downgrade` revisions, while `Atlas` offers declarative schema-as-code planning and destructive-change linting across PostgreSQL/MySQL/SQLite. Strictly superior for executing live SQL DDL, whereas `exact-lens` proves data-level invertibility `D(U(x), R(x)) = x` beforehand.

## 4. Competitive Comparison Matrix

| Dimension | `exact-lens` (`v0.1.0`) | `Pint` | `astropy.units` | Rust `uom` | `Frink` | `Cambria` | `Alembic` / `Atlas` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Exact `Z^8` SI + Currency** | **Yes** (`i128` / `Fraction`) | Runtime `float` | Runtime `float` | Compile `f32`/`f64` | **Yes** (arb-prec) | No | No |
| **2. Zero-ULP Rational Arithmetic** | **Yes** (`OVERFLOW_BLACK`) | Optional manual | No (float arrays) | No (primitives) | **Yes** | No | No |
| **3. AST `float` / `/` Static Audit** | **Yes** (`audit-ast`) | No | No | Type system | Language-level | No | No |
| **4. Bidirectional Lens `D(U(x), R(x))=x`** | **Yes** (`galois_mig`) | No | No | No | No | **Yes** (JSON graph) | Manual UP/DOWN |
| **5. Sealed Residual Ledger `R(x)`** | **Yes** (typed SHA-256) | No | No | No | No | No | No |
| **6. Auto `Boundary(S1)` Edge Synth** | **Yes** (extremal suite) | No | No | No | No | No | No |
| **7. Zero-Dep Py + Safe Rust** | **Yes** (`forbid(unsafe_code)`) | Python | NumPy/Astropy | Rust only | JVM | JS/TS | Python / Go |
| **8. Live SQL DDL Execution** | No (static prover) | No | No | No | No | No | **Yes** |
| **9. Vectorized NumPy / Array Ops** | No | **Yes** | **Yes** | `ndarray` wrap | No | No | No |
| **10. Physical Equivalencies (λ ↔ ν)** | No | Limited | **Yes** | No | Partial | No | No |
| **11. Native 7-Tool Stdio MCP** | **Yes** (`4 MiB` / `8000c`) | No | No | No | No | No | No |

## 5. When Competitors Are Strictly Superior

Choose a specialized alternative instead of `exact-lens` when your workload falls squarely into its strengths:

- **Vectorized scientific Python arrays and flexible text-based unit registries:** Choose **`Pint`** (`hgrecco/pint`).
- **Astronomy/astrophysics pipelines requiring physical equivalencies (wavelength $\leftrightarrow$ frequency):** Choose **`astropy.units`**.
- **Zero-cost compile-time SI enforcement in pure-Rust robotics or flight software:** Choose **`uom`** (`iliekturtles/uom`).
- **Interactive multi-unit physics calculation and backward equation solving:** Choose **`Frink`**.
- **Runtime peer-to-peer / CRDT JSON translation across app versions in TypeScript:** Choose **`Cambria`** (Ink & Switch).
- **Executing live relational DDL migrations against PostgreSQL, MySQL, or SQLite:** Choose **`Alembic`** or **`Atlas`**.
- **Academic bidirectional tree-transformation combinator theory:** Reference **`Boomerang`** (`DOI:10.1145/1040305.1040325`).

## 6. Verified Primary Sources

1. `Pint` — `https://github.com/hgrecco/pint`
2. `astropy.units` — `https://docs.astropy.org/en/stable/units/`
3. Rust `uom` (Units of Measurement) — `https://docs.rs/uom/`
4. `Frink` Programming Language — `https://frinklang.org/`
5. Foster et al., *Combinators for Bi-Directional Tree Transformations* (POPL 2005) — `https://doi.org/10.1145/1040305.1040325`
6. Ink & Switch `Cambria` — `https://www.inkandswitch.com/cambria/`, `https://github.com/inkandswitch/cambria`
7. `Alembic` (SQLAlchemy Migrations) — `https://alembic.sqlalchemy.org/`
8. `Atlas` (Schema-as-Code) — `https://atlasgo.io/`

## 7. Detailed Evaluation Rubric

| Evaluation Axis | `exact-lens` | `Pint` | `astropy.units` | `uom` | `Cambria` | `Alembic` / `Atlas` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Financial Zero-ULP Safety** | **Native** | Manual | Poor | Float | N/A | N/A |
| **Rollback Data-Loss Proof** | **Native (`R(x)`)** | N/A | N/A | N/A | Partial | Unverified |
| **Install Footprint** | **0 PyPI deps** | Low | Heavy (NumPy) | Rust crate | npm | Medium |
| **CI/CD Pre-Flight Speed** | **Milliseconds** | Fast | Moderate | Compile-time | Fast | Fast |
| **AI Agent / MCP Readiness** | **7 tools (`<=8000c`)** | None | None | None | None | None |
| **Zero-Egress Offline** | **Yes** | Yes | Yes | Yes | Yes | Local DB |

## 8. Complementary Production Pipeline

1. **Precision Static Gate (`exact-lens audit-ast`):** Blocks IEEE-754 `float` literals, `float()` coercions, and bare `/` division inside critical financial/settlement functions.
2. **Migration Invertibility Proof (`exact-lens pipeline`):** Synthesizes extremal `Boundary(S1)` records, verifies `D(U(x), R(x)) = x`, and seals `R(x)` with typed canonical SHA-256 hashes.
3. **Database Execution (`Alembic` / `Atlas`):** Applies the verified DDL changes against live PostgreSQL/MySQL/SQLite databases safely.
4. **Scientific Array Modeling (`Pint` / `astropy.units`):** Handles vectorized floating-point simulations where exact decimal/rational arithmetic is not required.

## 9. Risk & Limitation Summary

- **Not a live SQL runner:** Proves logical schema invertibility on records without connecting to production databases.
- **Not a NumPy array engine:** Exact `i128` rationals and `Fraction` values trade raw SIMD float throughput for zero-ULP correctness.
- **`i128` overflow boundary:** Extreme rational denominators trigger deterministic `OVERFLOW_BLACK` (fail-closed) rather than silent wraparound; use `--no-rust` Python `Fraction` when arbitrary-precision denominators are required.
- **Residual complement storage:** `R(x)` must be retained with appropriate `ttl_seconds` and `redaction_scope` if dropped fields contain sensitive data.

## 10. Frequently Asked Questions

- **Why include `Currency` as the 8th dimension of `Z^8`?** Adding monetary values to physical quantities (or incompatible units) causes silent domain errors; modeling `Currency` alongside the 7 SI base dimensions catches both in one unified lattice.
- **What is `Boundary(S1)`?** An automatically synthesized suite of adversarial edge records (`'00123'`, `'-0.00'`, `None`, `''`, `MAX_I64`, `MIN_I64`, 18-digit `Decimal`, UTF-8/BiDi) designed to expose lossy migrations immediately.
- **What happens if `exact-lens-worker` is not built?** `rust_bridge` falls back automatically to the bit-identical pure-Python `Fraction` engine.
- **Why cap MCP output at `8,000` characters?** Prevents silent stdout truncation in standard CLI coding-agent harnesses.

## 11. Verification & Sign-Off Criteria

- Confirm `exact-lens doctor --json` and `exact-lens-mcp --self-test` pass cleanly.
- Confirm `exact-lens eval-exact`, `audit-ast`, and `pipeline` execute deterministically offline.
- Confirm zero third-party runtime dependencies in `pyproject.toml`.
- Confirm `exact-lens-worker` enforces `#![forbid(unsafe_code)]`.
- Confirm all cited URLs and DOIs remain accurate each release cycle.
- Confirm typed canonical SHA-256 distinguishes `int`, `Decimal`, `str`, `bool`, and `null` identically in Rust and Python.


## 6. Decision Guide by Engineering Scenario

| Scenario | Recommended Tool | Why |
|---|---|---|
| Interactive scientific notebook with ad-hoc unit math | `Pint` or `astropy.units` | Rich unit registry, NumPy/Pandas array integration, and zero schema-contract overhead. |
| Compile-time-checked Rust physics engine or telemetry loop | `uom` | Zero-runtime-cost `Typenum` dimension checking across SI and custom quantity systems. |
| High-precision unit calculator with historical/currency factors | `Frink` | Dedicated expression syntax and built-in physical/historical constants database. |
| Bidirectional JSON/document sync across evolving local-first apps | `Cambria` | Lenses are designed specifically for peer-to-peer schema evolution with mergeable defaults. |
| Relational database DDL migrations with ordered rollbacks | `Alembic` or `Atlas` | Transactional SQL migration history, autogenerate diffs, and production schema locking. |
| Cross-language exact unit + schema + Galois lens verification | `exact-lens` | Enforces exact `Z^8` dimension vectors, bidirectional lens laws, typed canonical SHA-256 digests, and Rust/Python parity within a bounded Stdio MCP interface. |

## 7. Adoption Checklist for Teams Evaluating `exact-lens`

Before standardizing on `exact-lens` for a data or contract boundary, verify the following properties against your workload:

1. **Exactness requirement:** Confirm your pipeline cannot tolerate IEEE 754 binary rounding drift or silently dropped unit metadata during conversions.
2. **Bidirectionality requirement:** Identify the payload fields where a `PutGet` / `GetPut` / `PutPut` round-trip proof prevents silent data loss across schema versions.
3. **Wire-size envelope:** Ensure individual request payloads fit within the `4 MiB` stdin bound and that MCP tool consumers handle the `8000`-character response cap without truncating digests.
4. **Canonical digest contract:** Pin typed canonical SHA-256 checks so `int`, `Decimal`, `str`, `bool`, and `null` remain distinguishable between Rust and Python callers.
5. **Fallback boundary:** Keep relational DDL in `Alembic`/`Atlas` and dense numerical arrays in `astropy.units`/`Pint`; reserve `exact-lens` for the verified contract boundary between them.

## 8. Summary of Empirical Gaps Addressed

Existing ecosystems excel inside a single layer—numeric unit arithmetic (`Pint`, `astropy.units`, `uom`, `Frink`), bidirectional tree/schema lenses (`Boomerang`, `Cambria`), or transactional database migrations (`Alembic`, `Atlas`)—but leave a verification gap at the **cross-language contract boundary**. When a service must simultaneously prove dimensional consistency (`Z^8`), round-trip lens laws, exact scalar representation, and deterministic SHA-256 equivalence across Rust and Python under strict Stdio MCP bounds, teams previously had to stitch together ad-hoc validators and hand-rolled test harnesses. `exact-lens` closes that gap as a focused, auditable verification primitive rather than replacing any of those specialized tools.
