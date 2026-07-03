from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError


class UserNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("User not found")


class EmailAlreadyExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Email already in use")


class CannotManageUserError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("Cannot manage a user with that role")
