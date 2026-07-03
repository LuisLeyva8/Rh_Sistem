from app.core.exceptions import NotFoundError


class RuleNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Rule not found")
