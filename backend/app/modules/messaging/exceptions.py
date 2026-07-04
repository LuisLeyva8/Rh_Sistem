from app.core.exceptions import ConflictError, DomainError, NotFoundError


class MessageTemplateNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Message template not found")


class DuplicateTemplateCodeError(ConflictError):
    def __init__(self, code: str) -> None:
        super().__init__(
            "A template with this code already exists", details={"code": code}
        )


class NoRecipientError(DomainError):
    def __init__(self, channel: str) -> None:
        super().__init__(
            "Candidate has no contact info for this channel", details={"channel": channel}
        )
