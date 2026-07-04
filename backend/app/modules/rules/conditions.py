"""DSL de condiciones de reglas.

Árbol JSONB con grupos `all`/`any` y hojas `{field, op, value}` sobre campos
whitelisted del candidato. Se valida con Pydantic al guardar la regla y se
evalúa contra un contexto plano al ejecutarla.

Ejemplo:
    {"all": [
        {"field": "state", "op": "eq", "value": "invited"},
        {"field": "days_in_state", "op": "gte", "value": 3}
    ]}
"""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal, Self, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from app.modules.candidates.models import Candidate


class ConditionField(StrEnum):
    STATE = "state"
    SOURCE = "source"
    VACANCY_ID = "vacancy_id"
    AI_MATCH_SCORE = "ai_match_score"
    DAYS_IN_STATE = "days_in_state"
    # Score del último psicométrico completado (Fase 5); None si no hay.
    PSYCHOMETRIC_SCORE = "psychometric_score"
    # Score del último examen técnico calificado (Fase 6); None si no hay.
    TECHNICAL_EXAM_SCORE = "technical_exam_score"


class ConditionLeaf(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: ConditionField
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "not_in"]
    value: Any


class ConditionGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    all: list[Condition] | None = Field(default=None, min_length=1)
    any: list[Condition] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def exactly_one_combinator(self) -> Self:
        if (self.all is None) == (self.any is None):
            raise ValueError("condition group requires exactly one of 'all' or 'any'")
        return self


Condition = Union[ConditionLeaf, ConditionGroup]  # noqa: UP007 - forward refs recursivas

ConditionGroup.model_rebuild()

condition_adapter: TypeAdapter[Condition] = TypeAdapter(Condition)


def build_context(
    candidate: Candidate,
    now: datetime | None = None,
    *,
    psychometric_score: float | None = None,
    technical_exam_score: float | None = None,
) -> dict[str, Any]:
    """Contexto plano del candidato contra el que se evalúan las hojas."""
    reference = now or datetime.now(UTC)
    days_in_state = (reference - candidate.state_updated_at).total_seconds() / 86400
    return {
        ConditionField.STATE.value: candidate.state.value,
        ConditionField.SOURCE.value: candidate.source.value,
        ConditionField.VACANCY_ID.value: str(candidate.vacancy_id),
        ConditionField.AI_MATCH_SCORE.value: (
            float(candidate.ai_match_score) if candidate.ai_match_score is not None else None
        ),
        ConditionField.DAYS_IN_STATE.value: days_in_state,
        ConditionField.PSYCHOMETRIC_SCORE.value: psychometric_score,
        ConditionField.TECHNICAL_EXAM_SCORE.value: technical_exam_score,
    }


def _evaluate_leaf(leaf: ConditionLeaf, context: dict[str, Any]) -> bool:
    actual = context[leaf.field.value]
    if leaf.op == "in":
        return isinstance(leaf.value, list) and actual in leaf.value
    if leaf.op == "not_in":
        return isinstance(leaf.value, list) and actual not in leaf.value
    if leaf.op == "eq":
        return bool(actual == leaf.value)
    if leaf.op == "ne":
        return bool(actual != leaf.value)
    # Comparaciones numéricas: un valor ausente (ej. score IA aún no
    # calculado) nunca satisface la condición.
    if actual is None:
        return False
    try:
        actual_num = float(actual)
        expected_num = float(leaf.value)
    except (TypeError, ValueError):
        return False
    if leaf.op == "gt":
        return actual_num > expected_num
    if leaf.op == "gte":
        return actual_num >= expected_num
    if leaf.op == "lt":
        return actual_num < expected_num
    return actual_num <= expected_num


def evaluate_condition(condition: Condition, context: dict[str, Any]) -> bool:
    if isinstance(condition, ConditionLeaf):
        return _evaluate_leaf(condition, context)
    if condition.all is not None:
        return all(evaluate_condition(child, context) for child in condition.all)
    assert condition.any is not None  # garantizado por el validador
    return any(evaluate_condition(child, context) for child in condition.any)
