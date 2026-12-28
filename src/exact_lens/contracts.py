"""Generic rule and invariant contract decorators for exact-lens."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


@dataclass(frozen=True, slots=True)
class ContractSpec:
    """Metadata attached to a contracted Python function."""

    kind: str
    rule_id: str
    invariant: str
    strict: bool = True
    display_only: bool = False


def _attach_contract(
    func: Callable[P, R],
    spec: ContractSpec,
) -> Callable[P, R]:
    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        return func(*args, **kwargs)

    wrapper.__exact_lens_contract__ = spec  # type: ignore[attr-defined]
    return wrapper


def rule_contract(
    rule_id: str,
    *,
    invariant: str = "",
    strict: bool = True,
    display_only: bool = False,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Bind a named verification rule to a function for static AST auditing."""
    spec = ContractSpec(
        kind="rule",
        rule_id=rule_id,
        invariant=invariant,
        strict=strict,
        display_only=display_only,
    )

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        return _attach_contract(func, spec)

    return decorator


def invariant_contract(
    invariant: str,
    *,
    rule_id: str = "INV-EXACT",
    strict: bool = True,
    display_only: bool = False,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Bind an algebraic or Galois invertibility invariant to a function."""
    spec = ContractSpec(
        kind="invariant",
        rule_id=rule_id,
        invariant=invariant,
        strict=strict,
        display_only=display_only,
    )

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        return _attach_contract(func, spec)

    return decorator


def get_contract(obj: Any) -> ContractSpec | None:
    """Return attached ContractSpec if present, else None."""
    spec = getattr(obj, "__exact_lens_contract__", None)
    return spec if isinstance(spec, ContractSpec) else None
