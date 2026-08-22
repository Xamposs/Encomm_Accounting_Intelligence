"""Deterministic rules engine — pure Python rule implementations (blueprint §12)."""

from app.rules.registry import (
    DEFAULT_AMOUNT_TOLERANCE,
    DEFAULT_VAT_TOLERANCE,
    RULE_CATALOG,
    RULE_PACK_VERSION,
    RuleSpec,
    ensure_rules,
    resolver_defaults,
)

__all__ = [
    "DEFAULT_AMOUNT_TOLERANCE",
    "DEFAULT_VAT_TOLERANCE",
    "RULE_CATALOG",
    "RULE_PACK_VERSION",
    "RuleSpec",
    "ensure_rules",
    "resolver_defaults",
]