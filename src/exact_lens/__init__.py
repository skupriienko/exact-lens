"""exact-lens: Exact dimensional arithmetic & bidirectional Galois schema migration verifier."""

from __future__ import annotations

from exact_lens.contracts import ContractSpec, get_contract, invariant_contract, rule_contract
from exact_lens.dimexact import (
    DimensionMismatchError,
    DimVector,
    ExactPrecisionError,
    ExactQuantity,
    audit_ast_path,
    audit_ast_source,
    eval_exact_expr,
    parse_unit,
)
from exact_lens.galois_mig import (
    BoundarySynthesizer,
    GaloisLens,
    ResidualLedger,
    canonical_encode,
    canonical_row_sha256,
    verify_lens,
)
from exact_lens.pipeline import run_migration_pipeline

__version__ = "0.1.0"
__all__ = [
    "BoundarySynthesizer",
    "ContractSpec",
    "DimVector",
    "DimensionMismatchError",
    "ExactPrecisionError",
    "ExactQuantity",
    "GaloisLens",
    "ResidualLedger",
    "__version__",
    "audit_ast_path",
    "audit_ast_source",
    "canonical_encode",
    "canonical_row_sha256",
    "eval_exact_expr",
    "get_contract",
    "invariant_contract",
    "parse_unit",
    "rule_contract",
    "run_migration_pipeline",
    "verify_lens",
]
