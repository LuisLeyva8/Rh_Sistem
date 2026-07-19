from app.core.exceptions import ConflictError, DomainError, NotFoundError


class ProctoringSessionNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Proctoring session not found")


class ProctoringSessionExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("An active proctoring session already exists for this exam")


class ProctoringSessionNotActiveError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__("Proctoring session is not active", details={"status": status})


class InvalidEvidenceError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Invalid evidence file", details={"reason": reason})


class InvalidVideoSegmentError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Invalid video segment", details={"reason": reason})


class ProctoringEventNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Proctoring event not found")
