from app.core.exceptions import UnauthorizedError


class InvalidMagicLinkError(UnauthorizedError):
    """Token inexistente, revocado o vencido. Mensaje único a propósito:
    no revelar cuál de las tres causas fue."""

    def __init__(self) -> None:
        super().__init__("Invalid or expired access link")
