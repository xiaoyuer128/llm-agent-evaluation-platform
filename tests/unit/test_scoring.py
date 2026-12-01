"""T09: deterministic comparisons, aggregation, and failure semantics."""

from dataclasses import FrozenInstanceError
from decimal import ROUND_UP, Decimal, Inexact, localcontext

import pytest

from backend.app.adapters.base import ModelRequest
from backend.app.adapters.fake import FakeProvider
from backend.app.evaluation.rules import (
    exact_match,
    json_comparison,
    numeric_comparison,
    score_candidate,
)
from backend.app.evaluation.types import RuleConfig
from backend.app.schemas.datasets import LLMExpectation

_EXACT = RuleConfig("exact_match")
_NUMERIC = RuleConfig("numeric_comparison")
_JSON = RuleConfig("json_comparison")


@pytest.mark.parametrize(
    ("candidate", "answers", "matches"),
    [
        ("北京", ["北京"], True),
        ("Beijing", ["北京", "Beijing"], True),
        ("BEIJING", ["Beijing"], True),
        (" 北京\n", ["北京"], True),
        ("ＡＢＣ", ["ABC"], True),
        ("Straße", ["STRASSE"], True),
        ("\tＦＯＯ　", [" foo "], True),
        ("Bei jing", ["Beijing"], False),
        ("北京", ["上海"], False),
    ],
)
def test_exact_match(candidate: str, answers: list[str], matches: bool) -> None:
    result = exact_match(candidate, answers)
    assert result.status == "scored"
    assert result.score == Decimal(int(matches))
    assert result.reason_code == ("MATCH" if matches else "MISMATCH")


@pytest.mark.parametrize(
    ("candidate", "answer", "option"),
    [
        ("ＡＢＣ", "ABC", "normalize_nfkc"),
        (" ABC ", "ABC", "strip_whitespace"),
        ("abc", "ABC", "casefold"),
    ],
)
def test_exact_normalization_switches_are_independent(
    candidate: str, answer: str, option: str
) -> None:
    assert exact_match(candidate, [answer], RuleConfig("exact_match", **{option: False})).score == 0


@pytest.mark.parametrize("answers", [[], [""], ["  "], ["ok", None], "answer", None])
def test_bad_exact_expectation_is_a_technical_failure(answers: object) -> None:
    result = exact_match("answer", answers)
    assert (result.status, result.score, result.reason_code) == (
        "failed",
        None,
        "INVALID_EXPECTATION",
    )


def test_exact_candidate_type_mismatch_is_valid_zero() -> None:
    result = exact_match(7, ["7"])
    assert (result.status, result.score, result.reason_code) == ("scored", 0, "INVALID_CANDIDATE")


@pytest.mark.parametrize(
    ("candidate", "expectation", "score"),
    [
        (100, {"value": "100.00"}, 1),
        ("-12", {"value": "-12.0"}, 1),
        ("100.01", {"value": "100", "abs_tol": "0.01"}, 1),
        ("100.01000000000000000000000000000001", {"value": "100", "abs_tol": "0.01"}, 0),
        ("-110", {"value": "-100", "rel_tol": "0.1"}, 1),
        (110, {"value": "100", "abs_tol": "9", "rel_tol": "0.1"}, 1),
        (110, {"value": "100", "abs_tol": "10", "rel_tol": "0.09"}, 1),
        (111, {"value": "100", "abs_tol": "10", "rel_tol": "0.1"}, 0),
        (".02", {"value": "0", "abs_tol": "0.02", "rel_tol": "1"}, 1),
        (".0001", {"value": "0", "rel_tol": "1"}, 0),
        ("1e-3", {"value": "0.001"}, 1),
        (Decimal("0.1") + Decimal("0.2"), {"value": "0.3"}, 1),
        (0.3, {"value": "0.3"}, 1),
        (0.30000000000000004, {"value": "0.3"}, 0),
        ("-1e-100000", {"value": "1e100000", "abs_tol": "1e100000"}, 0),
        ("1e-100000", {"value": "1e100000", "abs_tol": "1e100000"}, 1),
    ],
)
def test_decimal_comparison(candidate: object, expectation: object, score: int) -> None:
    result = numeric_comparison(candidate, expectation)
    assert result.status == "scored"
    assert result.score == Decimal(score)


@pytest.mark.parametrize(
    "candidate",
    [
        "1,000",
        "1_000",
        "1 kg",
        " 1 ",
        "NaN",
        True,
        float("nan"),
        float("inf"),
        Decimal("-Infinity"),
    ],
)
def test_bad_numeric_candidates_are_valid_zero(candidate: object) -> None:
    result = numeric_comparison(candidate, {"value": "1"})
    assert (result.status, result.score, result.reason_code) == ("scored", 0, "INVALID_CANDIDATE")


@pytest.mark.parametrize(
    "expectation",
    [
        {"value": "1", "abs_tol": "-0.01"},
        {"value": "1", "rel_tol": "-0.01"},
        {"value": "1", "abs_tol": None},
        {"value": "1 kg"},
        {"value": "1", "unit": "kg"},
        {"value": True},
        {"value": 1.0},
        {"value": "Infinity"},
        {"value": "NaN"},
        {},
    ],
)
def test_bad_numeric_expectations_are_technical_failures(expectation: object) -> None:
    result = numeric_comparison(1, expectation)
    assert (result.status, result.score, result.reason_code) == (
        "failed",
        None,
        "INVALID_EXPECTATION",
    )


@pytest.mark.parametrize(
    ("candidate", "expected", "reason", "path"),
    [
        ({"age": 18, "name": "Alice"}, {"name": "Alice", "age": 18}, "MATCH", None),
        ({"list": [{"x": [None, True]}]}, {"list": [{"x": [None, True]}]}, "MATCH", None),
        ([2, 1], [1, 2], "JSON_VALUE_MISMATCH", "/0"),
        ({"x": []}, {"x": [1]}, "JSON_ARRAY_LENGTH_MISMATCH", "/x"),
        ({"user": {}}, {"user": {"age": 18}}, "JSON_MISSING_FIELD", "/user/age"),
        (
            {"user": {"age": 18, "private-unknown-key": 4}},
            {"user": {"age": 18}},
            "JSON_EXTRA_FIELD",
            "/user",
        ),
        (None, None, "MATCH", None),
        (None, 0, "JSON_TYPE_MISMATCH", ""),
        ([True], [1], "JSON_TYPE_MISMATCH", "/0"),
        (0.1, 0.10000000000000002, "JSON_VALUE_MISMATCH", ""),
        (1, 1.0, "MATCH", None),
        ("1", 1, "JSON_TYPE_MISMATCH", ""),
        ({"~key/": False}, {"~key/": True}, "JSON_VALUE_MISMATCH", "/~0key~1"),
        ((1, 2), [1, 2], "INVALID_CANDIDATE", None),
        ({1: "non-JSON key"}, {}, "INVALID_CANDIDATE", None),
        ([float("nan")], [], "INVALID_CANDIDATE", None),
        ([float("inf")], [], "INVALID_CANDIDATE", None),
    ],
)
def test_json_comparison(
    candidate: object, expected: object, reason: str, path: str | None
) -> None:
    result = json_comparison(candidate, {"value": expected})
    assert result.status == "scored"
    assert result.score == Decimal(int(reason == "MATCH"))
    assert (result.reason_code, result.mismatch_path) == (reason, path)


def test_json_allow_extra_fields_is_recursive_and_validates_ignored_values() -> None:
    config = RuleConfig("json_comparison", allow_extra_fields=True)
    expected = {"value": {"nested": [{"id": 1}]}}
    candidate = {"nested": [{"id": 1, "unexpected": None}], "extra": "ok"}
    assert json_comparison(candidate, expected, config).score == 1
    assert json_comparison(candidate, expected, _JSON).score == 0
    assert json_comparison({"nested": [{}]}, expected, config).mismatch_path == "/nested/0/id"
    invalid = json_comparison(candidate | {"extra": float("inf")}, expected, config)
    assert (invalid.score, invalid.reason_code) == (0, "INVALID_CANDIDATE")


@pytest.mark.parametrize(
    "expectation", [None, {}, {"value": object()}, {"value": {"x": float("nan")}}]
)
def test_invalid_json_expectation_is_a_technical_failure(expectation: object) -> None:
    result = json_comparison({}, expectation)
    assert (result.status, result.score, result.reason_code) == (
        "failed",
        None,
        "INVALID_EXPECTATION",
    )


def test_json_evidence_is_stable_and_excludes_candidate_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    expected = {"value": {"z": "ok", "a": "yes"}}
    first = json_comparison({"z": "private-value-1", "a": "private-value-2"}, expected)
    second = json_comparison({"a": "private-value-2", "z": "private-value-1"}, expected)
    assert first == second
    assert first.mismatch_path == "/a"
    assert "private-value" not in repr(first) + caplog.text


def test_single_rule_accepts_the_published_llm_expectation_schema() -> None:
    raw = LLMExpectation.model_validate({"json": {"value": {"name": "Alice", "age": 18}}})
    expectation = raw.model_dump(by_alias=True, exclude_unset=True)
    result = score_candidate({"age": 18, "name": "Alice"}, expectation, [_JSON])
    assert (result.outcome, result.rule_score, result.final_score, result.weight_coverage) == (
        "succeeded",
        Decimal("1.0000"),
        Decimal("1.0000"),
        Decimal("1.0000"),
    )
    assert result.error_code is None


def test_scores_fake_response_output_and_schema_with_default_numeric_tolerances() -> None:
    request = ModelRequest(model_name="echo", input="0.125")
    output = FakeProvider().invoke(request).output
    raw = LLMExpectation.model_validate(
        {"accepted_answers": ["0.125"], "numeric": {"value": "0.125"}, "json": {"value": "0.125"}}
    )
    result = score_candidate(
        output, raw.model_dump(by_alias=True, exclude_unset=True), (_EXACT, _NUMERIC, _JSON)
    )
    assert result.rule_score == result.final_score == result.weight_coverage == Decimal("1.0000")
    assert [item.score for item in result.evidence] == [Decimal("1")] * 3


def test_weighted_rules_and_optional_coverage() -> None:
    rules = (
        RuleConfig("exact_match", Decimal("3")),
        _NUMERIC,
        RuleConfig("json_comparison", Decimal("1"), required=False),
    )
    expectation = {"accepted_answers": ["10"], "numeric": {"value": "9"}}
    result = score_candidate("10", expectation, rules)
    assert (result.outcome, result.rule_score, result.final_score, result.weight_coverage) == (
        "succeeded",
        Decimal("0.7500"),
        Decimal("0.7500"),
        Decimal("0.8000"),
    )
    assert tuple(event.status for event in result.evidence) == ("scored", "scored", "skipped")
    assert result.evidence[-1].score is None
    assert result.evidence[-1].reason_code == "OPTIONAL_EXPECTATION_MISSING"
    assert result == score_candidate("10", expectation, rules)


def test_hard_gate_preserves_the_raw_rule_score() -> None:
    rules = (
        RuleConfig("exact_match", Decimal("3")),
        RuleConfig("numeric_comparison", hard_gate=True),
    )
    missed = score_candidate("10", {"accepted_answers": ["10"], "numeric": {"value": "9"}}, rules)
    assert (missed.outcome, missed.rule_score, missed.final_score, missed.error_code) == (
        "succeeded",
        Decimal("0.7500"),
        Decimal("0.0000"),
        None,
    )
    passed = score_candidate("10", {"accepted_answers": ["9"], "numeric": {"value": "10"}}, rules)
    assert (passed.rule_score, passed.final_score, passed.error_code) == (
        Decimal("0.2500"),
        Decimal("0.2500"),
        None,
    )


def test_technical_failure_takes_priority_over_hard_gate_and_keeps_evidence() -> None:
    rules = (RuleConfig("exact_match", hard_gate=True), _NUMERIC)
    result = score_candidate("wrong", {"accepted_answers": ["right"]}, rules)
    assert (result.outcome, result.rule_score, result.final_score, result.error_code) == (
        "failed",
        None,
        None,
        "MISSING_EXPECTATION",
    )
    assert result.weight_coverage == Decimal("0.5000")
    assert [(event.status, event.score) for event in result.evidence] == [
        ("scored", Decimal("0")),
        ("failed", None),
    ]


def test_successful_zero_differs_from_missing_or_bad_expectation() -> None:
    valid_zero = score_candidate(
        "wrong", {"accepted_answers": ["right"], "numeric": {"value": "1"}}, [_EXACT, _NUMERIC]
    )
    assert (valid_zero.outcome, valid_zero.rule_score, valid_zero.final_score) == (
        "succeeded",
        Decimal("0.0000"),
        Decimal("0.0000"),
    )
    assert valid_zero.weight_coverage == Decimal("1.0000")
    malformed = score_candidate("wrong", {"numeric": {"value": "invalid"}}, [_NUMERIC])
    assert (malformed.outcome, malformed.final_score, malformed.error_code) == (
        "failed",
        None,
        "INVALID_EXPECTATION",
    )


def test_optional_invalid_expectation_is_not_skipped() -> None:
    config = RuleConfig("numeric_comparison", required=False)
    result = score_candidate("10", {"accepted_answers": ["10"], "numeric": None}, [_EXACT, config])
    assert (result.outcome, result.rule_score, result.final_score, result.error_code) == (
        "failed",
        None,
        None,
        "INVALID_EXPECTATION",
    )
    assert result.evidence[1].status == "failed"
    assert result.weight_coverage == Decimal("0.5000")


def test_no_effective_rules_and_unconfigured_expectations() -> None:
    optional = RuleConfig("exact_match", required=False)
    no_rules = score_candidate("10", {}, [optional])
    assert (
        no_rules.outcome,
        no_rules.final_score,
        no_rules.error_code,
        no_rules.weight_coverage,
    ) == ("failed", None, "NO_VALID_RULES", Decimal("0.0000"))
    assert no_rules.evidence[0].status == "skipped"
    unconfigured = score_candidate(
        "10", {"accepted_answers": ["10"], "numeric": {"value": "10"}}, [_EXACT]
    )
    assert (unconfigured.outcome, unconfigured.final_score, unconfigured.error_code) == (
        "failed",
        None,
        "UNCONFIGURED_EXPECTATION",
    )
    malformed = score_candidate("10", {"accepted_answers": ["10"], "numeric": None}, [_EXACT])
    assert malformed.error_code == "INVALID_EXPECTATION"


@pytest.mark.parametrize(
    "values",
    [
        {"weight": Decimal("0")},
        {"weight": Decimal("-0.1")},
        {"weight": True},
        {"weight": 1},
        {"weight": Decimal("NaN")},
        {"weight": Decimal("Infinity")},
        {"hard_gate": True, "required": False},
        {"required": 1},
    ],
)
def test_rule_config_validation(values: dict) -> None:
    with pytest.raises(ValueError, match="^INVALID_RULE_CONFIG$"):
        RuleConfig("exact_match", **values)


def test_duplicate_rules_empty_config_and_immutability() -> None:
    with pytest.raises(FrozenInstanceError):
        _EXACT.weight = Decimal("3")
    for configs in ([], [_EXACT, RuleConfig("exact_match", Decimal("2"))]):
        result = score_candidate("x", {"accepted_answers": ["x"]}, configs)
        assert (result.outcome, result.final_score, result.error_code, result.evidence) == (
            "failed",
            None,
            "INVALID_RULE_CONFIG",
            (),
        )


@pytest.mark.parametrize(
    ("pass_weight", "fail_weight", "expected"),
    [
        ("1", "5", "0.1667"),
        ("1", "31", "0.0313"),
        ("999949999999999999999999999999999999", "50000000000000000000000000000001", "0.9999"),
    ],
)
def test_half_up_does_not_round_intermediate_weights_or_inherit_decimal_context(
    pass_weight: str, fail_weight: str, expected: str
) -> None:
    rules = (
        RuleConfig("exact_match", Decimal(pass_weight)),
        RuleConfig("numeric_comparison", Decimal(fail_weight)),
    )
    expectation = {"accepted_answers": ["10"], "numeric": {"value": "9"}}
    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        result = score_candidate("10", expectation, rules)
    assert str(result.rule_score) == expected
    assert str(result.final_score) == expected


def test_extreme_weight_exponents_preserve_both_sides_of_a_rounding_boundary() -> None:
    exact = RuleConfig("exact_match", Decimal("1e100000000"))
    numeric = RuleConfig("numeric_comparison", Decimal("31e100000000"))
    optional = RuleConfig("json_comparison", Decimal("1e-100000000"), required=False)
    expectation = {"accepted_answers": ["10"], "numeric": {"value": "9"}}

    tie = score_candidate("10", expectation, [exact, numeric, optional])
    below = score_candidate(
        "10", expectation | {"json": {"value": "wrong"}}, [exact, numeric, optional]
    )
    above = score_candidate(
        "10", expectation | {"json": {"value": "10"}}, [exact, numeric, optional]
    )

    assert tie.rule_score == Decimal("0.0313")
    assert below.rule_score == Decimal("0.0312")
    assert above.rule_score == Decimal("0.0313")
    assert tie.weight_coverage == Decimal("1.0000")
    assert below.evidence[-1].weight == Decimal("1e-100000000")
