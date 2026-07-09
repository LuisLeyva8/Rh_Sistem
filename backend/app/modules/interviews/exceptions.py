from app.core.exceptions import ConflictError, DomainError, NotFoundError


class InterviewNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Interview not found")


class InvalidInterviewerError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Invalid interviewer", details={"reason": reason})


class InterviewNotScheduledError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__("Interview is not scheduled", details={"status": status})


class InterviewNotEvaluableError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "Interview cannot be evaluated in its current status", details={"status": status}
        )


class EvaluationExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("This evaluator already submitted an evaluation for the interview")


class EvaluationNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("This evaluator has not submitted an evaluation for the interview yet")
