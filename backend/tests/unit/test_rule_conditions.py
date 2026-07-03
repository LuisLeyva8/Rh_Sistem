from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.rules.conditions import (
    build_context,
    condition_adapter,
    evaluate_condition,
)


def _context(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "state": "psychometric_done",
        "source": "manual",
        "vacancy_id": str(uuid4()),
        "ai_match_score": 85.0,
        "days_in_state": 1.5,
    }
    base.update(overrides)
    return base


def _evaluate(condition: dict[str, Any], context: dict[str, Any]) -> bool:
    return evaluate_condition(condition_adapter.validate_python(condition), context)


def test_leaf_operators() -> None:
    ctx = _context()
    assert _evaluate({"field": "state", "op": "eq", "value": "psychometric_done"}, ctx)
    assert _evaluate({"field": "state", "op": "ne", "value": "new"}, ctx)
    assert _evaluate({"field": "ai_match_score", "op": "gt", "value": 80}, ctx)
    assert _evaluate({"field": "ai_match_score", "op": "lte", "value": 85}, ctx)
    assert not _evaluate({"field": "ai_match_score", "op": "gte", "value": 90}, ctx)
    assert _evaluate({"field": "state", "op": "in", "value": ["new", "psychometric_done"]}, ctx)
    assert _evaluate({"field": "source", "op": "not_in", "value": ["indeed"]}, ctx)


def test_numeric_comparison_with_missing_score_is_false() -> None:
    ctx = _context(ai_match_score=None)

    assert not _evaluate({"field": "ai_match_score", "op": "gt", "value": 80}, ctx)


def test_all_any_nesting() -> None:
    ctx = _context()
    condition = {
        "all": [
            {"field": "state", "op": "eq", "value": "psychometric_done"},
            {
                "any": [
                    {"field": "ai_match_score", "op": "gt", "value": 95},
                    {"field": "days_in_state", "op": "lt", "value": 2},
                ]
            },
        ]
    }

    assert _evaluate(condition, ctx)
    assert not _evaluate(condition, _context(days_in_state=3.0, ai_match_score=50.0))


def test_group_requires_exactly_one_combinator() -> None:
    leaf = {"field": "state", "op": "eq", "value": "new"}
    with pytest.raises(ValidationError):
        condition_adapter.validate_python({"all": [leaf], "any": [leaf]})
    with pytest.raises(ValidationError):
        condition_adapter.validate_python({})


def test_unknown_field_rejected() -> None:
    with pytest.raises(ValidationError):
        condition_adapter.validate_python({"field": "salary", "op": "eq", "value": 1})


def test_build_context_days_in_state() -> None:
    class FakeCandidate:
        state = type("S", (), {"value": "invited"})()
        source = type("S", (), {"value": "manual"})()
        vacancy_id = uuid4()
        ai_match_score = None
        state_updated_at = datetime.now(UTC) - timedelta(days=3)

    context = build_context(FakeCandidate())  # type: ignore[arg-type]

    assert context["state"] == "invited"
    assert context["ai_match_score"] is None
    assert 2.9 < context["days_in_state"] < 3.1
