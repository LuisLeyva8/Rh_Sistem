"""Schema tipado de preguntas y cálculo de score.

Las preguntas viven como JSONB pero se validan con estos modelos al crear o
editar la prueba (`extra="forbid"`: un typo falla al guardar, no a mitad de
una aplicación). Cada opción tiene un puntaje; el score final se normaliza
a 0-100 contra el máximo alcanzable.
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.modules.psychometrics.exceptions import (
    InvalidAnswersError,
    InvalidTestQuestionsError,
)


class TestOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=50)
    label: str = Field(min_length=1, max_length=500)
    score: float = Field(default=0, ge=0, le=100)


class TestQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    text: str = Field(min_length=1, max_length=2000)
    options: list[TestOption] = Field(min_length=2, max_length=10)

    @model_validator(mode="after")
    def unique_option_values(self) -> Self:
        values = [option.value for option in self.options]
        if len(values) != len(set(values)):
            raise ValueError("option values must be unique within a question")
        return self


class TestQuestionnaire(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[TestQuestion] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def unique_question_ids(self) -> Self:
        ids = [question.id for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("question ids must be unique")
        return self

    @model_validator(mode="after")
    def scorable(self) -> Self:
        if self.max_score() <= 0:
            raise ValueError("questionnaire must have at least one option with score > 0")
        return self

    def max_score(self) -> float:
        return sum(max(option.score for option in q.options) for q in self.questions)


def validate_questions(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Valida y normaliza la lista de preguntas; lanza error de dominio con
    el detalle Pydantic."""
    try:
        parsed = TestQuestionnaire.model_validate({"questions": raw})
    except ValidationError as exc:
        raise InvalidTestQuestionsError(exc.errors()) from exc
    return [question.model_dump(mode="json") for question in parsed.questions]


def sanitize_questions(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Versión para el candidato: sin puntajes por opción."""
    return [
        {
            "id": question["id"],
            "text": question["text"],
            "options": [
                {"value": option["value"], "label": option["label"]}
                for option in question["options"]
            ],
        }
        for question in questions
    ]


def compute_score(
    questions: list[dict[str, Any]], answers: dict[str, str]
) -> Decimal:
    """Score 0-100. `answers` mapea id de pregunta (como string, viene de
    JSON) → value de la opción elegida. Exige todas las preguntas
    respondidas con opciones existentes."""
    questionnaire = TestQuestionnaire.model_validate({"questions": questions})

    missing = [q.id for q in questionnaire.questions if str(q.id) not in answers]
    if missing:
        raise InvalidAnswersError(f"unanswered questions: {missing}")
    extra = [key for key in answers if key not in {str(q.id) for q in questionnaire.questions}]
    if extra:
        raise InvalidAnswersError(f"unknown question ids: {extra}")

    raw_score = 0.0
    for question in questionnaire.questions:
        chosen = answers[str(question.id)]
        option = next((o for o in question.options if o.value == chosen), None)
        if option is None:
            raise InvalidAnswersError(
                f"question {question.id}: option '{chosen}' does not exist"
            )
        raw_score += option.score

    normalized = Decimal(raw_score) / Decimal(questionnaire.max_score()) * Decimal(100)
    return normalized.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
