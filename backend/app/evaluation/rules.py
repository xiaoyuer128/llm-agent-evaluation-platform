"""Pure deterministic rules for candidate output and published LLM expectations."""

import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from decimal import (
    MAX_EMAX,
    MIN_EMIN,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_HALF_UP,
    Context,
    Decimal,
    DecimalException,
    Inexact,
    InvalidOperation,
    Overflow,
    localcontext,
)

from backend.app.evaluation.types import RuleConfig, RuleEvidence, RuleName, RuleStatus, ScoreResult

_ZERO = Decimal("0")
_ONE = Decimal("1")
_SCORE_ZERO = Decimal("0.0000")
_SCORE_UNIT = Decimal("0.0001")
_DECIMAL_TEXT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _evidence(
    config: RuleConfig,
    status: RuleStatus,
    reason: str,
    score: Decimal | None = None,
    path: str | None = None,
) -> RuleEvidence:
    return RuleEvidence(
        config.name, score, config.weight, config.required, config.hard_gate, status, reason, path
    )


def _check_rule(config: RuleConfig, name: RuleName) -> None:
    if not isinstance(config, RuleConfig) or config.name != name:
        raise ValueError("INVALID_RULE_CONFIG")


def _normalize(text: str, config: RuleConfig) -> str:
    if config.normalize_nfkc:
        text = unicodedata.normalize("NFKC", text)
    if config.strip_whitespace:
        text = text.strip()
    return text.casefold() if config.casefold else text


def exact_match(
    candidate: object,
    accepted_answers: object,
    config: RuleConfig = RuleConfig("exact_match"),
) -> RuleEvidence:
    """Compare text with one or more nonblank answers."""
    _check_rule(config, "exact_match")
    if (
        not isinstance(accepted_answers, list)
        or not accepted_answers
        or any(type(answer) is not str or not answer.strip() for answer in accepted_answers)
    ):
        return _evidence(config, "failed", "INVALID_EXPECTATION")
    if type(candidate) is not str:
        return _evidence(config, "scored", "INVALID_CANDIDATE", _ZERO)
    normalized = _normalize(candidate, config)
    if any(normalized == _normalize(answer, config) for answer in accepted_answers):
        return _evidence(config, "scored", "MATCH", _ONE)
    return _evidence(config, "scored", "MISMATCH", _ZERO)


def _decimal(value: object) -> Decimal | None:
    if isinstance(value, Decimal):
        number = value
    elif type(value) in (int, float, str):
        raw = str(value) if type(value) is float else value
        if isinstance(raw, str) and not _DECIMAL_TEXT.fullmatch(raw):
            return None
        try:
            number = Decimal(raw, context=Context(traps=[InvalidOperation]))
        except InvalidOperation:
            return None
    else:
        return None
    return number if number.is_finite() else None


def _numeric_expectation(expectation: object) -> tuple[Decimal, Decimal, Decimal] | None:
    if not isinstance(expectation, Mapping) or set(expectation) - {"value", "abs_tol", "rel_tol"}:
        return None
    fields = (
        expectation.get("value"),
        expectation.get("abs_tol", "0"),
        expectation.get("rel_tol", "0"),
    )
    if any(type(field) is not str for field in fields):
        return None
    reference, absolute, relative = (_decimal(field) for field in fields)
    if reference is None or absolute is None or relative is None or min(absolute, relative) < 0:
        return None
    return reference, absolute, relative


def _within_tolerance(
    candidate: Decimal, reference: Decimal, absolute: Decimal, relative: Decimal
) -> bool:
    if candidate == reference:
        return True
    precision = len(relative.as_tuple().digits) + len(reference.as_tuple().digits)
    with localcontext(
        Context(
            prec=precision,
            rounding=ROUND_CEILING,
            Emin=MIN_EMIN,
            Emax=MAX_EMAX,
            traps=[InvalidOperation, Overflow, Inexact],
        )
    ) as context:
        tolerance = max(absolute, relative * reference.copy_abs())
        if tolerance.is_zero():
            return False
        # Ceiling can never turn an out-of-range difference into a pass. At this
        # precision the tolerance itself is exactly representable, so the boundary
        # remains inclusive without expanding large differences in exponents.
        context.prec = max(
            len(tolerance.as_tuple().digits), MIN_EMIN - tolerance.as_tuple().exponent + 1
        )
        context.traps[Overflow] = False
        context.traps[Inexact] = False
        high, low = sorted((candidate, reference), reverse=True)
        return high - low <= tolerance


def numeric_comparison(
    candidate: object,
    expectation: object,
    config: RuleConfig = RuleConfig("numeric_comparison"),
) -> RuleEvidence:
    """Compare finite Decimal values whose units have already been aligned."""
    _check_rule(config, "numeric_comparison")
    expected = _numeric_expectation(expectation)
    if expected is None:
        return _evidence(config, "failed", "INVALID_EXPECTATION")
    value = _decimal(candidate)
    if value is None:
        return _evidence(config, "scored", "INVALID_CANDIDATE", _ZERO)
    try:
        passed = _within_tolerance(value, *expected)
    except DecimalException:
        return _evidence(config, "failed", "INVALID_EXPECTATION")
    reason = "WITHIN_TOLERANCE" if passed else "OUTSIDE_TOLERANCE"
    return _evidence(config, "scored", reason, _ONE if passed else _ZERO)


def _valid_json(value: object) -> bool:
    if type(value) is dict:
        return all(type(key) is str and _valid_json(child) for key, child in value.items())
    if type(value) is list:
        return all(_valid_json(child) for child in value)
    if type(value) is float:
        return _decimal(value) is not None
    return value is None or type(value) in (bool, int, str)


def _is_json(value: object) -> bool:
    try:
        return _valid_json(value)
    except RecursionError:
        return False


def _pointer(parent: str, key: str | int) -> str:
    token = str(key).replace("~", "~0").replace("/", "~1")
    return f"{parent}/{token}"


def _json_mismatch(
    candidate: object, expected: object, allow_extra: bool, path: str = ""
) -> tuple[str, str] | None:
    if type(candidate) in (int, float) and type(expected) in (int, float):
        return None if _decimal(candidate) == _decimal(expected) else ("JSON_VALUE_MISMATCH", path)
    if type(candidate) is not type(expected):
        return "JSON_TYPE_MISMATCH", path
    if isinstance(expected, dict):
        assert isinstance(candidate, dict)
        missing = expected.keys() - candidate.keys()
        if missing:
            return "JSON_MISSING_FIELD", _pointer(path, min(missing))
        if not allow_extra and candidate.keys() - expected.keys():
            # Keep candidate-only keys out of evidence.
            return "JSON_EXTRA_FIELD", path
        for key in sorted(expected):
            mismatch = _json_mismatch(
                candidate[key], expected[key], allow_extra, _pointer(path, key)
            )
            if mismatch is not None:
                return mismatch
    elif isinstance(expected, list):
        assert isinstance(candidate, list)
        if len(candidate) != len(expected):
            return "JSON_ARRAY_LENGTH_MISMATCH", path
        for index, (actual, reference) in enumerate(zip(candidate, expected, strict=True)):
            mismatch = _json_mismatch(actual, reference, allow_extra, _pointer(path, index))
            if mismatch is not None:
                return mismatch
    elif candidate != expected:
        return "JSON_VALUE_MISMATCH", path
    return None


def json_comparison(
    candidate: object, expectation: object, config: RuleConfig = RuleConfig("json_comparison")
) -> RuleEvidence:
    """Compare JSON values using an expectation wrapper with a required value key."""
    _check_rule(config, "json_comparison")
    if (
        not isinstance(expectation, Mapping)
        or set(expectation) != {"value"}
        or not _is_json(expectation["value"])
    ):
        return _evidence(config, "failed", "INVALID_EXPECTATION")
    if not _is_json(candidate):
        return _evidence(config, "scored", "INVALID_CANDIDATE", _ZERO)
    mismatch = _json_mismatch(candidate, expectation["value"], config.allow_extra_fields)
    if mismatch is not None:
        reason, path = mismatch
        return _evidence(config, "scored", reason, _ZERO, path)
    return _evidence(config, "scored", "MATCH", _ONE)


type Rule = Callable[[object, object, RuleConfig], RuleEvidence]

_RULES: dict[RuleName, tuple[str, Rule]] = {
    "exact_match": ("accepted_answers", exact_match),
    "numeric_comparison": ("numeric", numeric_comparison),
    "json_comparison": ("json", json_comparison),
}
_EXPECTATION_KEYS = frozenset(field for field, _ in _RULES.values())


def _score_rule(
    candidate: object, expectation: Mapping[str, object], config: RuleConfig
) -> RuleEvidence:
    field, scorer = _RULES[config.name]
    if field in expectation:
        return scorer(candidate, expectation[field], config)
    if config.required:
        return _evidence(config, "failed", "MISSING_EXPECTATION")
    return _evidence(config, "skipped", "OPTIONAL_EXPECTATION_MISSING")


def _round_ratio(numerator: Decimal, denominator: Decimal) -> Decimal:
    # The caller uses ROUND_DOWN with at least five significant digits. Every
    # four-place half-up boundary in [0, 1] is representable at that precision.
    return (numerator / denominator).quantize(_SCORE_UNIT, rounding=ROUND_HALF_UP)


def _working_weights(weights: list[Decimal]) -> list[Decimal]:
    # At a four-place half-up boundary, cross multiplication gives integer
    # coefficients of magnitude at most 20,000. With at most three terms, an
    # exponent gap this wide lets the upper group dominate unless it cancels
    # exactly. Shortening only wider gaps preserves which side of every
    # rounding boundary the score and coverage fall on.
    parts = [weight.as_tuple().digits for weight in weights]
    gap_limit = max(map(len, parts)) + 6
    ordered_indices = sorted(range(len(weights)), key=weights.__getitem__, reverse=True)
    adjusted = 0
    previous = weights[ordered_indices[0]].adjusted()
    result = weights.copy()
    for index in ordered_indices:
        current = weights[index].adjusted()
        adjusted -= min(previous - current, gap_limit)
        digits = parts[index]
        result[index] = Decimal((0, digits, adjusted - len(digits) + 1))
        previous = current
    return result


def _aggregate(evidence: tuple[RuleEvidence, ...]) -> tuple[Decimal | None, Decimal]:
    weights = _working_weights([item.weight for item in evidence])
    # Include one carry digit so weight sums remain exact even for long decimals.
    precision = (
        max(weight.adjusted() for weight in weights)
        - min(weight.as_tuple().exponent for weight in weights)
        + 2
    )
    with localcontext(
        Context(
            prec=max(5, precision),
            rounding=ROUND_DOWN,
            Emin=MIN_EMIN,
            Emax=MAX_EMAX,
            traps=[InvalidOperation, Overflow],
        )
    ):
        total = sum(weights[1:], weights[0])
        entries = tuple(zip(evidence, weights, strict=True))
        valid = sum((weight for item, weight in entries if item.status == "scored"), _ZERO)
        passed = sum((weight for item, weight in entries if item.score == _ONE), _ZERO)
        coverage = _round_ratio(valid, total)
        return (_round_ratio(passed, valid) if valid else None), coverage


def score_candidate(
    candidate: object, expectation: Mapping[str, object], rules: Sequence[RuleConfig]
) -> ScoreResult:
    """Score an expectation mapping, such as a by-alias, exclude-unset schema dump.

    Every supplied expectation needs a configured rule. Only omitted optional
    expectations can be skipped.
    """
    configs = tuple(rules)
    if (
        not configs
        or any(not isinstance(config, RuleConfig) for config in configs)
        or len({config.name for config in configs}) != len(configs)
    ):
        return ScoreResult("failed", None, None, None, "INVALID_RULE_CONFIG", ())
    if not isinstance(expectation, Mapping):
        evidence = tuple(_evidence(config, "failed", "INVALID_EXPECTATION") for config in configs)
        return ScoreResult("failed", None, None, _SCORE_ZERO, "INVALID_EXPECTATION", evidence)

    evidence = tuple(_score_rule(candidate, expectation, config) for config in configs)
    try:
        rule_score, coverage = _aggregate(evidence)
    except (DecimalException, ValueError):
        return ScoreResult("failed", None, None, None, "INVALID_RULE_CONFIG", evidence)

    unused = expectation.keys() - {_RULES[config.name][0] for config in configs}
    invalid_unused = any(
        field in unused and scorer(None, expectation[field], RuleConfig(name)).status == "failed"
        for name, (field, scorer) in _RULES.items()
    )
    if (
        expectation.keys() - _EXPECTATION_KEYS
        or invalid_unused
        or any(item.reason_code == "INVALID_EXPECTATION" for item in evidence)
    ):
        return ScoreResult("failed", None, None, coverage, "INVALID_EXPECTATION", evidence)
    if any(item.status == "failed" for item in evidence):
        return ScoreResult("failed", None, None, coverage, "MISSING_EXPECTATION", evidence)
    if unused:
        return ScoreResult("failed", None, None, coverage, "UNCONFIGURED_EXPECTATION", evidence)
    if rule_score is None:
        return ScoreResult("failed", None, None, coverage, "NO_VALID_RULES", evidence)

    gate_failed = any(item.hard_gate and item.score == _ZERO for item in evidence)
    final_score = _SCORE_ZERO if gate_failed else rule_score
    return ScoreResult("succeeded", rule_score, final_score, coverage, None, evidence)
