from decimal import Decimal

import pytest

from app.modules.psychometrics.exceptions import InvalidAnswersError, InvalidTestQuestionsError
from app.modules.psychometrics.scoring import (
    compute_score,
    sanitize_questions,
    validate_questions,
)

QUESTIONS = [
    {
        "id": 1,
        "text": "¿Cómo reaccionas bajo presión?",
        "options": [
            {"value": "a", "label": "Me bloqueo", "score": 0},
            {"value": "b", "label": "Priorizo y sigo", "score": 10},
        ],
    },
    {
        "id": 2,
        "text": "¿Prefieres trabajar en equipo?",
        "options": [
            {"value": "a", "label": "Nunca", "score": 0},
            {"value": "b", "label": "A veces", "score": 5},
            {"value": "c", "label": "Siempre", "score": 10},
        ],
    },
]


def test_validate_questions_normalizes_with_defaults() -> None:
    normalized = validate_questions(QUESTIONS)

    assert len(normalized) == 2
    assert normalized[0]["options"][0]["score"] == 0.0


def test_validate_questions_rejects_duplicate_ids() -> None:
    duplicated = [QUESTIONS[0], {**QUESTIONS[1], "id": 1}]

    with pytest.raises(InvalidTestQuestionsError):
        validate_questions(duplicated)


def test_validate_questions_rejects_unscorable() -> None:
    zero_scores = [
        {
            "id": 1,
            "text": "Pregunta sin puntaje",
            "options": [
                {"value": "a", "label": "Uno", "score": 0},
                {"value": "b", "label": "Dos", "score": 0},
            ],
        }
    ]

    with pytest.raises(InvalidTestQuestionsError):
        validate_questions(zero_scores)


def test_validate_questions_rejects_unknown_keys() -> None:
    with pytest.raises(InvalidTestQuestionsError):
        validate_questions([{**QUESTIONS[0], "weight": 3}])


def test_sanitize_strips_scores() -> None:
    sanitized = sanitize_questions(validate_questions(QUESTIONS))

    assert all("score" not in option for q in sanitized for option in q["options"])
    assert sanitized[0]["text"] == QUESTIONS[0]["text"]


def test_compute_score_normalizes_to_100() -> None:
    questions = validate_questions(QUESTIONS)

    perfect = compute_score(questions, {"1": "b", "2": "c"})
    partial = compute_score(questions, {"1": "b", "2": "b"})
    zero = compute_score(questions, {"1": "a", "2": "a"})

    assert perfect == Decimal("100.00")
    assert partial == Decimal("75.00")
    assert zero == Decimal("0.00")


def test_compute_score_requires_all_answers() -> None:
    questions = validate_questions(QUESTIONS)

    with pytest.raises(InvalidAnswersError):
        compute_score(questions, {"1": "b"})
    with pytest.raises(InvalidAnswersError):
        compute_score(questions, {"1": "b", "2": "c", "99": "a"})
    with pytest.raises(InvalidAnswersError):
        compute_score(questions, {"1": "b", "2": "zz"})
