"""Validación de contenido de archivos subidos (hardening, Fase 11).

El Content-Type lo declara el cliente: además se verifica la firma (magic
bytes) del archivo real. Un .exe renombrado a .pdf no pasa.
"""
from app.core.exceptions import DomainError

# Prefijos de firma por content-type aceptado en la plataforma.
_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "application/pdf": (b"%PDF",),
    "image/png": (b"\x89PNG",),
    "image/jpeg": (b"\xff\xd8",),
    # DOCX = ZIP; DOC = OLE2.
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": (b"PK\x03\x04",),
    "application/msword": (b"\xd0\xcf\x11\xe0",),
}


class FileSignatureMismatchError(DomainError):
    def __init__(self, content_type: str) -> None:
        super().__init__(
            "File content does not match its declared type",
            details={"content_type": content_type},
        )


def validate_file_signature(content_type: str, data: bytes) -> None:
    """Lanza si los bytes no corresponden al content-type declarado. Tipos
    sin firma conocida no se validan (la whitelist de cada endpoint manda)."""
    signatures = _SIGNATURES.get(content_type)
    if signatures is None:
        return
    if not any(data.startswith(signature) for signature in signatures):
        raise FileSignatureMismatchError(content_type)
