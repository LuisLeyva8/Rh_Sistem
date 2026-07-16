"""Puerto de storage de objetos (S3/MinIO), mismo patrón que
IdentityAdminPort: Protocol como puerto, implementación MinIO detrás, fake
en tests. El cliente `minio` es síncrono: cada llamada corre en threadpool.
"""
import io
import json
from datetime import timedelta
from functools import lru_cache
from typing import Protocol
from urllib.parse import quote, urlparse

import anyio.to_thread
import structlog
from minio import Minio
from minio.error import S3Error

from app.core.config import Settings, get_settings

logger = structlog.get_logger(__name__)


class StoragePort(Protocol):
    async def put_object(self, key: str, data: bytes, content_type: str) -> None: ...

    async def get_object(self, key: str) -> bytes: ...

    async def presigned_get_url(
        self, key: str, *, filename: str, expires_minutes: int = 15
    ) -> str: ...

    async def public_url(self, key: str) -> str: ...

    async def remove_object(self, key: str) -> None: ...


def _client(endpoint_url: str, settings: Settings) -> Minio:
    parsed = urlparse(endpoint_url)
    return Minio(
        parsed.netloc,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
        secure=parsed.scheme == "https",
        region=settings.s3_region,
    )


class MinioStorage:
    """Storage sobre un bucket dado (documentos por defecto). Sube/borra
    contra el endpoint interno (red docker); las URLs presignadas se firman
    contra el endpoint público para que el navegador pueda abrirlas."""

    def __init__(self, settings: Settings, bucket: str | None = None) -> None:
        self._bucket = bucket or settings.s3_documents_bucket
        self._internal = _client(settings.s3_endpoint_url, settings)
        self._public = _client(settings.s3_public_endpoint_url, settings)
        self._public_endpoint_url = settings.s3_public_endpoint_url

    async def put_object(self, key: str, data: bytes, content_type: str) -> None:
        await anyio.to_thread.run_sync(
            lambda: self._internal.put_object(
                self._bucket, key, io.BytesIO(data), len(data), content_type=content_type
            )
        )

    async def get_object(self, key: str) -> bytes:
        def _read() -> bytes:
            response = self._internal.get_object(self._bucket, key)
            try:
                return bytes(response.read())
            finally:
                response.close()
                response.release_conn()

        return await anyio.to_thread.run_sync(_read)

    async def presigned_get_url(
        self, key: str, *, filename: str, expires_minutes: int = 15
    ) -> str:
        return await anyio.to_thread.run_sync(
            lambda: self._public.presigned_get_object(
                self._bucket,
                key,
                expires=timedelta(minutes=expires_minutes),
                response_headers={
                    "response-content-disposition": f'attachment; filename="{filename}"'
                },
            )
        )

    async def public_url(self, key: str) -> str:
        """URL directa sin firma ni expiración. Solo válida en buckets con
        política de lectura pública (ver `minio-init` en docker-compose:
        anonymous download en el bucket de logos) — en un bucket privado
        esta URL da 403."""
        return f"{self._public_endpoint_url.rstrip('/')}/{self._bucket}/{quote(key)}"

    async def remove_object(self, key: str) -> None:
        await anyio.to_thread.run_sync(lambda: self._internal.remove_object(self._bucket, key))


@lru_cache
def _default_storage() -> MinioStorage:
    return MinioStorage(get_settings())


@lru_cache
def _proctoring_storage() -> MinioStorage:
    settings = get_settings()
    return MinioStorage(settings, bucket=settings.s3_proctoring_bucket)


@lru_cache
def _logos_storage() -> MinioStorage:
    settings = get_settings()
    return MinioStorage(settings, bucket=settings.s3_logos_bucket)


def get_storage() -> StoragePort:
    """Dependencia FastAPI; los tests la sobreescriben con un fake."""
    return _default_storage()


def get_proctoring_storage() -> StoragePort:
    """Bucket `proctoring-evidence` (evidencias y exámenes escaneados)."""
    return _proctoring_storage()


def get_logos_storage() -> StoragePort:
    """Bucket `tenant-logos`, público: logos embebidos en portal y correos."""
    return _logos_storage()


def _public_read_policy(bucket: str) -> str:
    return json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{bucket}/*"],
                }
            ],
        }
    )


def _ensure_buckets_sync(settings: Settings) -> None:
    """En docker-compose local, el servicio `minio-init` crea los buckets
    (`mc mb`) antes de que arranque el backend. En Railway (y cualquier otro
    entorno sin ese job) nadie los crea, así que el backend se autocura al
    levantar: crea los que falten y aplica lectura pública al de logos."""
    client = _client(settings.s3_endpoint_url, settings)
    for bucket in (
        settings.s3_documents_bucket,
        settings.s3_proctoring_bucket,
        settings.s3_logos_bucket,
    ):
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            logger.info("storage_bucket_created", bucket=bucket)
    try:
        client.set_bucket_policy(
            settings.s3_logos_bucket, _public_read_policy(settings.s3_logos_bucket)
        )
    except S3Error:
        logger.warning("storage_bucket_policy_failed", bucket=settings.s3_logos_bucket)


async def ensure_buckets() -> None:
    await anyio.to_thread.run_sync(lambda: _ensure_buckets_sync(get_settings()))
