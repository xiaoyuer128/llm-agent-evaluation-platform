"""Immutable inputs and outputs for deterministic scoring."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

type RuleName = Literal["exact_match", "numeric_comparison", "json_comparison"]
type RuleStatus = Literal["scored", "skipped", "failed"]
type ScoreError = Literal[
    "INVALID_RULE_CONFIG",
    "MISSING_EXPECTATION",
    "INVALID_EXPECTATION",
    "NO_VALID_RULES",
    "UNCONFIGURED_EXPECTATION",
]

RULE_NAMES = frozenset({"exact_match", "numeric_comparison", "json_comparison"})


@dataclass(frozen=True, slots=True)
class RuleConfig:
    name: RuleName
    weight: Decimal = Decimal("1")
    required: bool = True
    hard_gate: bool = False
    normalize_nfkc: bool = True
    strip_whitespace: bool = True
    casefold: bool = True
    allow_extra_fields: bool = False

    def __post_init__(self) -> None:
        flags = (
            self.required,
            self.hard_gate,
            self.normalize_nfkc,
            self.strip_whitespace,
            self.casefold,
            self.allow_extra_fields,
        )
        if (
            not isinstance(self.name, str)
            or self.name not in RULE_NAMES
            or not isinstance(self.weight, Decimal)
            or not self.weight.is_finite()
            or self.weight <= 0
            or any(type(flag) is not bool for flag in flags)
            or (self.hard_gate and not self.required)
        ):
            raise ValueError("INVALID_RULE_CONFIG")


@dataclass(frozen=True, slots=True)
class RuleEvidence:
    rule_name: RuleName
    score: Decimal | None
    weight: Decimal
    required: bool
    hard_gate: bool
    status: RuleStatus
    reason_code: str
    mismatch_path: str | None = None


@dataclass(frozen=True, slots=True)
class ScoreResult:
    outcome: Literal["succeeded", "failed"]
    rule_score: Decimal | None
    final_score: Decimal | None
    weight_coverage: Decimal | None
    error_code: ScoreError | None
    evidence: tuple[RuleEvidence, ...]
