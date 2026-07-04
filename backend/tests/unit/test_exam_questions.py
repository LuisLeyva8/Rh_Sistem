from decimal import Decimal
from typing import Any

import pytest

from app.modules.exams.exceptions import InvalidExamAnswersError, InvalidExamQuestionsError
from app.modules.exams.questions import (
    ExamQuestionnaire,
    normalize_score,
    open_questions,
    sanitize_exam_questions,
    score_multiple_choice,
    validate_answers,
    validate_exam_questions,
)

MC_QUESTION: dict[str, Any] = {
    "id": 1,
    "kind": "multiple_choice",
    "text": "¿Qué es un índice en PostgreSQL?",
    "points": 1,
    "options": [
        {"value": "a", "label": "Una tabla auxiliar para acelerar búsquedas"},
        {"value": "b", "label": "Un tipo de dato"},
    ],
    "correct_value": "a",
    "expected_answer": None,
}

OPEN_QUESTION: dict[str, Any] = {
    "id": 2,
    "kind": "open",
    "text": "Explica qué es RLS",
    "points": 2,
    "options": None,
    "correct_value": None,
    "expected_answer": "Row Level Security: políticas por fila en Postgres",
}


def test_validate_exam_questions_ok() -> None:
    validated = validate_exam_questions([MC_QUESTION, OPEN_QUESTION])
    assert len(validated) == 2
    assert validated[0]["kind"] == "multiple_choice"


@pytest.mark.parametrize(
    "broken",
    [
        # MC sin opciones suficientes.
        {**MC_QUESTION, "options": [{"value": "a", "label": "Única"}]},
        # correct_value no existe entre las opciones.
        {**MC_QUESTION, "correct_value": "z"},
        # Abierta sin guía de respuesta.
        {**OPEN_QUESTION, "expected_answer": None},
        # Puntos fuera de rango.
        {**MC_QUESTION, "points": 0},
    ],
)
def test_validate_exam_questions_rejects(broken: dict[str, Any]) -> None:
    with pytest.raises(InvalidExamQuestionsError):
        validate_exam_questions([broken])


def test_validate_exam_questions_rejects_duplicate_ids() -> None:
    with pytest.raises(InvalidExamQuestionsError):
        validate_exam_questions([MC_QUESTION, {**OPEN_QUESTION, "id": 1}])


def test_sanitize_removes_correct_answers_and_guides() -> None:
    sanitized = sanitize_exam_questions([MC_QUESTION, OPEN_QUESTION])
    assert all("correct_value" not in q and "expected_answer" not in q for q in sanitized)
    assert sanitized[0]["options"] == [
        {"value": "a", "label": "Una tabla auxiliar para acelerar búsquedas"},
        {"value": "b", "label": "Un tipo de dato"},
    ]
    assert "options" not in sanitized[1]


def test_validate_answers_requires_all_and_known() -> None:
    questions = [MC_QUESTION, OPEN_QUESTION]
    with pytest.raises(InvalidExamAnswersError):
        validate_answers(questions, {"1": "a"})  # falta la 2
    with pytest.raises(InvalidExamAnswersError):
        validate_answers(questions, {"1": "a", "2": "x", "9": "y"})  # id desconocido
    with pytest.raises(InvalidExamAnswersError):
        validate_answers(questions, {"1": "z", "2": "texto"})  # opción inexistente
    with pytest.raises(InvalidExamAnswersError):
        validate_answers(questions, {"1": "a", "2": "   "})  # abierta vacía
    questionnaire = validate_answers(questions, {"1": "a", "2": "RLS filtra filas"})
    assert isinstance(questionnaire, ExamQuestionnaire)


def test_mc_scoring_and_normalization() -> None:
    questionnaire = ExamQuestionnaire.model_validate(
        {"questions": [MC_QUESTION, OPEN_QUESTION]}
    )
    detail, earned = score_multiple_choice(questionnaire, {"1": "a", "2": "lo que sea"})
    assert earned == 1.0
    assert detail == [
        {
            "question_id": 1,
            "kind": "multiple_choice",
            "earned_points": 1,
            "max_points": 1,
            "correct": True,
        }
    ]
    assert [q.id for q in open_questions(questionnaire)] == [2]
    assert questionnaire.max_points() == 3.0
    assert normalize_score(1.0, 3.0) == Decimal("33.33")
    assert normalize_score(3.0, 3.0) == Decimal("100.00")
