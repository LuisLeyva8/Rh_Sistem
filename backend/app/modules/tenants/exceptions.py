from app.core.exceptions import DomainError, NotFoundError


class PlanNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Subscription plan not found")


class TenantNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Tenant not found")


class TenantInactiveError(DomainError):
    def __init__(self) -> None:
        super().__init__("Tenant is not active")
