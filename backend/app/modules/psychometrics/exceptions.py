from collections.abc import Mapping, Sequence
from typing import Any

from app.core.exceptions import ConflictError, DomainError, NotFoundError


class PsychometricTestNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Psychometric test not found")


class GlobalTestReadOnlyError(DomainError):
    def __init__(self) -> None:
        super().__init__("Global tests are managed by the platform, not by tenants")


class InvalidTestQuestionsError(DomainError):
    def __init__(self, errors: Sequence[Mapping[str, Any]]) -> None:
        super().__init__(
            "Invalid test questions",
            details={
                "errors": [
                    {"loc": list(e.get("loc", ())), "msg": e.get("msg", "")} for e in errors
                ]
            },
        )


class ResultNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Psychometric result not found")


class PendingResultExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Candidate already has this test pending")


class ResultNotPendingError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__("Result is not pending", details={"status": status})


class InvalidAnswersError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Invalid answers", details={"reason": reason})
