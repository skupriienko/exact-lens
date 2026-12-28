# Security Policy

## Reporting a Vulnerability

Please do not open public issues for security vulnerabilities.
Report privately via GitHub Security Advisories for this repository.

## Security Guarantees

- Zero third-party Python runtime dependencies (`dependencies = []`).
- Pure Safe Rust (`#![forbid(unsafe_code)]`) with zero external crates.
- Subprocess invocations use `shell=False`, bounded stdin/payload (`<= 4 MiB`), and explicit timeouts.
- Stdio MCP server enforces `<= 4 MiB` per-request stdin limit and `<= 8000` character response cap.
