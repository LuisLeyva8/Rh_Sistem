from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError


class UserNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("User not found")


class EmailAlreadyExistsError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Email already in use")


class CannotManageUserError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("Cannot manage a user with that role")


class CannotDeactivateSelfError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("Cannot deactivate your own account")


class InvalidCredentialsError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__("Current password is incorrect")


class InvalidVerificationTokenError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__("Invalid or expired verification link")


class UserAlreadyVerifiedError(ConflictError):
    def __init__(self) -> None:
        super().__init__("User is already verified")
