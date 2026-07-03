from app.core.exceptions import DomainError, ForbiddenError, NotFoundError


class VacancyNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Vacancy not found")


class MissingVacancyPermissionError(ForbiddenError):
    def __init__(self) -> None:
        super().__init__("User lacks permission to create vacancies")


class InvalidRecruiterError(DomainError):
    def __init__(self) -> None:
        super().__init__("Assigned recruiter must be an active RH user of this tenant")


class InvalidWorkflowTemplateError(DomainError):
    def __init__(self) -> None:
        super().__init__("Workflow template must exist in this tenant and be published")
