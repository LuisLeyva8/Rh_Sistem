from collections.abc import Mapping, Sequence
from typing import Any

from app.core.exceptions import ConflictError, DomainError, NotFoundError


class WorkflowTemplateNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Workflow template not found")


class TemplateNotEditableError(ConflictError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "Only draft templates can be modified", details={"status": status}
        )


class TemplateNotPublishableError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Template cannot be published", details={"reason": reason})


class InvalidBlockConfigError(DomainError):
    def __init__(self, block_type: str, errors: Sequence[Mapping[str, Any]]) -> None:
        super().__init__(
            "Invalid block config",
            details={
                "block_type": block_type,
                "errors": [
                    {"loc": list(e.get("loc", ())), "msg": e.get("msg", "")} for e in errors
                ],
            },
        )


class WorkflowInstanceNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Candidate has no workflow instance")


class WorkflowNotAdvanceableError(DomainError):
    def __init__(self, reason: str) -> None:
        super().__init__("Workflow cannot advance", details={"reason": reason})
