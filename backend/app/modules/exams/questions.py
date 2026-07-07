"""Schema tipado de preguntas de examen técnico + scoring.

Las preguntas las genera Claude (structured outputs) y se validan aquí antes
de persistir. Dos tipos:
- `multiple_choice`: 2-6 opciones, una correcta → se califica determinista.
- `open`: respuesta libre con `expected_answer` como guía → la califica la
  IA (grading.py) con crédito parcial.
El score final se normaliza 0-100 contra los puntos totales.
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.modules.exams.exceptions import InvalidExamAnswersError, InvalidExamQuestionsError

# JSON Schema de la salida del modelo al GENERAR un examen (sin constraints
# numéricos: structured outputs no los soporta; la validación fina es local).
EXAM_GENERATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "kind": {"type": "string", "enum": ["multiple_choice", "open"]},
                    "text": {"type": "string"},
                    "points": {"type": "number"},
                    "options": {
                        "type": ["array", "null"],
                        "items": {
                            "type": "object",
                            "properties": {
                                "value": {"type": "string"},
                                "label": {"type": "string"},
                            },
                            "required": ["value", "label"],
                            "additionalProperties": False,
                        },
                    },
                    "correct_value": {"type": ["string", "null"]},
                    "expected_answer": {"type": ["string", "null"]},
                },
                "required": [
                    "id",
                    "kind",
                    "text",
                    "points",
                    "options",
                    "correct_value",
                    "expected_answer",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["title", "description", "questions"],
    "additionalProperties": False,
}

# JSON Schema de la salida del modelo al CALIFICAR respuestas abiertas.
EXAM_GRADING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "grades": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question_id": {"type": "integer"},
                    "score": {"type": "number"},
                    "feedback": {"type": "string"},
                },
                "required": ["question_id", "score", "feedback"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["grades"],
    "additionalProperties": False,
}


class ExamOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=10)
    label: str = Field(min_length=1, max_length=1000)


class ExamQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    kind: Literal["multiple_choice", "open"]
    text: str = Field(min_length=1, max_length=4000)
    points: float = Field(gt=0, le=10)
    options: list[ExamOption] | None = None
    correct_value: str | None = None
    expected_answer: str | None = None
    # Solo aplica a "open": quién califica esta pregunta. Ausente en preguntas
    # generadas por IA (anteriores a esta feature) => default "ai", mismo
    # comportamiento de siempre.
    grading_mode: Literal["ai", "human"] = "ai"

    @model_validator(mode="after")
    def consistent_by_kind(self) -> Self:
        if self.kind == "multiple_choice":
            if self.grading_mode == "human":
                raise ValueError("grading_mode='human' only applies to open questions")
            if not self.options or len(self.options) < 2:
                raise ValueError("multiple_choice requires at least 2 options")
            values = [option.value for option in self.options]
            if len(values) != len(set(values)):
                raise ValueError("option values must be unique")
            if self.correct_value not in values:
                raise ValueError("correct_value must match one of the options")
        else:
            if self.grading_mode == "ai" and not self.expected_answer:
                raise ValueError("open questions with grading_mode='ai' require expected_answer")
        return self


class ExamQuestionnaire(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[ExamQuestion] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        ids = [question.id for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("question ids must be unique")
        return self

    def max_points(self) -> float:
        return sum(question.points for question in self.questions)


def validate_exam_questions(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    try:
        parsed = ExamQuestionnaire.model_validate({"questions": raw})
    except ValidationError as exc:
        raise InvalidExamQuestionsError(exc.errors()) from exc
    return [question.model_dump(mode="json") for question in parsed.questions]


def sanitize_exam_questions(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Versión para el candidato: sin respuesta correcta ni guía."""
    sanitized = []
    for question in questions:
        item: dict[str, Any] = {
            "id": question["id"],
            "kind": question["kind"],
            "text": question["text"],
            "points": question["points"],
        }
        if question["kind"] == "multiple_choice":
            item["options"] = [
                {"value": option["value"], "label": option["label"]}
                for option in question["options"]
            ]
        sanitized.append(item)
    return sanitized


def validate_answers(
    questions: list[dict[str, Any]], answers: dict[str, str]
) -> ExamQuestionnaire:
    """Exige todas las preguntas respondidas; en MC la opción debe existir.
    Devuelve el cuestionario parseado para el scoring."""
    questionnaire = ExamQuestionnaire.model_validate({"questions": questions})
    known_ids = {str(question.id) for question in questionnaire.questions}
    missing = sorted(known_ids - set(answers))
    if missing:
        raise InvalidExamAnswersError(f"unanswered questions: {missing}")
    extra = sorted(set(answers) - known_ids)
    if extra:
        raise InvalidExamAnswersError(f"unknown question ids: {extra}")
    for question in questionnaire.questions:
        if question.kind == "multiple_choice":
            chosen = answers[str(question.id)]
            assert question.options is not None
            if chosen not in {option.value for option in question.options}:
                raise InvalidExamAnswersError(
                    f"question {question.id}: option '{chosen}' does not exist"
                )
        elif not answers[str(question.id)].strip():
            raise InvalidExamAnswersError(f"question {question.id}: empty answer")
    return questionnaire


def score_multiple_choice(
    questionnaire: ExamQuestionnaire, answers: dict[str, str]
) -> tuple[list[dict[str, Any]], float]:
    """Detalle por pregunta MC (puntos obtenidos) y suma de puntos MC."""
    detail: list[dict[str, Any]] = []
    earned = 0.0
    for question in questionnaire.questions:
        if question.kind != "multiple_choice":
            continue
        correct = answers[str(question.id)] == question.correct_value
        points = question.points if correct else 0.0
        earned += points
        detail.append(
            {
                "question_id": question.id,
                "kind": "multiple_choice",
                "earned_points": points,
                "max_points": question.points,
                "correct": correct,
            }
        )
    return detail, earned


def normalize_score(earned_points: float, max_points: float) -> Decimal:
    normalized = Decimal(str(earned_points)) / Decimal(str(max_points)) * Decimal(100)
    return normalized.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def open_questions(questionnaire: ExamQuestionnaire) -> list[ExamQuestion]:
    return [question for question in questionnaire.questions if question.kind == "open"]
