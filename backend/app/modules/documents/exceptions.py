from app.core.exceptions import DomainError, NotFoundError


class DocumentNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Document not found")


class UnsupportedFileTypeError(DomainError):
    def __init__(self, content_type: str, allowed: list[str]) -> None:
        super().__init__(
            "Unsupported file type",
            details={"content_type": content_type, "allowed": allowed},
        )


class FileTooLargeError(DomainError):
    def __init__(self, size_bytes: int, max_bytes: int) -> None:
        super().__init__(
            "File exceeds the size limit",
            details={"size_bytes": size_bytes, "max_bytes": max_bytes},
        )
