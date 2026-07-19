from app.core.exceptions import ConflictError, DomainError, NotFoundError


class JobApplicationNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Job application not found")


class DuplicateApplicationError(ConflictError):
    def __init__(self) -> None:
        super().__init__("You already applied to this vacancy")


class ApplicationNotPendingError(DomainError):
    def __init__(self) -> None:
        super().__init__("This application has already been reviewed")


class VacancyNotAcceptingApplicationsError(DomainError):
    def __init__(self) -> None:
        super().__init__("This vacancy is not open for public applications")
