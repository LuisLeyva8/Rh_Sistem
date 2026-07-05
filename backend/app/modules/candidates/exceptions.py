from app.core.exceptions import ConflictError, DomainError, NotFoundError


class CandidateNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Candidate not found")


class DuplicateCandidateError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Candidate already applied to this vacancy")


class VacancyNotOpenError(DomainError):
    def __init__(self) -> None:
        super().__init__("Candidates can only be registered on an open vacancy")


class InvalidStateTransitionError(DomainError):
    def __init__(self, from_state: object, to_state: object, reason: str) -> None:
        super().__init__(
            "Invalid candidate state transition",
            details={"from": str(from_state), "to": str(to_state), "reason": reason},
        )
