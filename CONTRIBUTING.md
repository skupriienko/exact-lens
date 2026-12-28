# Contributing

Thank you for contributing to `exact-lens`!

## Development Setup

```bash
pip install -e ".[dev]"
pytest -q -W error tests
ruff check src tests
mypy --strict src/exact_lens
cargo test --manifest-path rust/Cargo.toml
cargo clippy --manifest-path rust/Cargo.toml -- -D warnings
```

## Standards

- Zero third-party runtime dependencies in `[project].dependencies`.
- Pure Safe Rust (`#![forbid(unsafe_code)]`) with zero external crates.
- Keep functions small (`CC <= 10`) and free of circular imports between `dimexact` and `galois_mig`.
- Never commit build artifacts, caches, or local filesystem paths.
