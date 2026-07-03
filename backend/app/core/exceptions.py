from typing import Any


class AppError(Exception):
    """Base de todas las excepciones de la aplicación.

    Los handlers globales la traducen a una respuesta JSON consistente:
    {"error": {"code": ..., "message": ..., "details": ...}}
    """

    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str = "Internal error", *, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class DomainError(AppError):
    """Violación de una regla de negocio."""

    status_code = 400
    code = "domain_error"


class IdentityProviderError(AppError):
    """Fallo al comunicarse con Keycloak (Admin API)."""

    status_code = 502
    code = "identity_provider_error"
