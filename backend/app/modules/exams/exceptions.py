from collections.abc import Mapping, Sequence
from typing import Any

from app.core.exceptions import ConflictError, DomainError, NotFoundError


class ExamNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Technical exam not found")


class ExamNotReadyError(DomainError):
    def __init__(self, status: str) -> None:
        super().__init__("Exam is not ready to be assigned", details={"status": status})


class InvalidExamQuestionsError(DomainError):
    def __init__(self, errors: Sequence[Mapping[str, Any]]) -> None:
        super().__init__(
            "Invalid exam questions",
            details={
                "errors": [
                    {"loc": list(e.get("loc", ())), "msg": e.get("msg", "")} for e in errors
                ]
            },
        )


class ExamResultNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Exam result not found")


class PendingExamExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Candidate already has this exam pending")


class ExamResultNotPendingError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__("Exam result is not pending", details={"status": status})


class InvalidExamAnswersError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Invalid exam answers", details={"reason": reason})


class ExamNotEditableError(ConflictError):
    def __init__(self, reason: str) -> None:
        super().__init__("Exam cannot be edited", details={"reason": reason})


class ExamResultNotPendingReviewError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "Exam result is not pending manual review", details={"status": status}
        )


class ManualGradeMismatchError(DomainError):
    def __init__(self, missing: Sequence[int], extra: Sequence[int]) -> None:
        super().__init__(
            "Manual grades do not match pending questions",
            details={"missing": list(missing), "extra": list(extra)},
        )
