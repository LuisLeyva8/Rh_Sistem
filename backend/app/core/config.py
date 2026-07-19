import json
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _force_asyncpg(url: str) -> str:
    """Railway (y otros PaaS) inyectan DATABASE_URL sin driver
    (postgresql:// o postgres://), lo que hace que SQLAlchemy caiga al
    dialecto sync psycopg2 (no instalado, solo asyncpg)."""
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    """Configuración global de la aplicación, leída de variables de entorno."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "dev"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://rhconnect:rhconnect@localhost:5433/rhconnect"
    # URL con rol dueño del esquema; solo la usan las migraciones Alembic.
    database_admin_url: str | None = None
    # Pool explícito (default SQLAlchemy es 5+10=15, insuficiente con >100
    # usuarios concurrentes). backend y worker corren procesos separados,
    # cada uno abre su propio pool — sumar ambos contra max_connections
    # de postgres al ajustar.
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_recycle_seconds: int = 1800
    redis_url: str = "redis://localhost:6379/0"

    # URL interna (red docker) para llamadas backend → keycloak (JWKS).
    keycloak_server_url: str = "http://localhost:8081"
    keycloak_realm: str = "rh-connect"
    # Issuer público tal como aparece en los tokens emitidos al navegador.
    keycloak_issuer: str = "http://localhost:8081/realms/rh-connect"
    keycloak_audience: str = "rh-connect-api"
    # Client confidencial con service account (manage-users) para aprovisionar
    # usuarios vía Keycloak Admin API.
    keycloak_admin_client_id: str = "rh-connect-api"
    keycloak_admin_client_secret: str = "dev-api-secret"
    # Client público (ROPC) usado por el frontend para login; el backend lo
    # reutiliza para verificar la contraseña actual en el cambio de contraseña.
    keycloak_public_client_id: str = "rh-connect-web"
    # Admin bootstrap del propio Keycloak (master realm, client admin-cli).
    # Lo usa app.deploy_railway para crear realm roles y usuarios demo en
    # despliegues donde Keycloak no arranca con --import-realm (Railway):
    # el client de servicio de arriba solo tiene manage-users/view-users,
    # insuficiente para crear roles. Sin estas credenciales, ese paso se omite.
    keycloak_bootstrap_admin_username: str | None = None
    keycloak_bootstrap_admin_password: str | None = None
    # Password de los usuarios demo (superadmin/tenantadmin/rh1) creados por
    # app.deploy_railway. Cambiar en cualquier entorno accesible públicamente.
    seed_demo_password: str = "admin123"

    # Storage S3/MinIO. El endpoint interno lo usa el backend (red docker);
    # el público firma URLs presignadas que abre el navegador del usuario.
    s3_endpoint_url: str = "http://localhost:9000"
    s3_public_endpoint_url: str = "http://localhost:9000"
    # Región fija: evita que el SDK de minio intente resolverla llamando al
    # endpoint público (inalcanzable desde el propio contenedor backend).
    s3_region: str = "us-east-1"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_documents_bucket: str = "documents"
    s3_proctoring_bucket: str = "proctoring-evidence"
    # Bucket con política pública de lectura: logos de tenant embebidos en
    # <img> (portal, correos) necesitan URL permanente, no presignada.
    s3_logos_bucket: str = "tenant-logos"

    # IA (Gemini API). Sin API key los jobs de IA fallan con error claro;
    # el resto de la plataforma funciona normal.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ai_max_tokens: int = 16000

    # SMTP para envío real de correo (candidatos, notificaciones). Sin
    # SMTP_HOST configurado el envío cae a solo-log (dev): el resto de la
    # plataforma funciona normal.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str = "no-reply@rh-connect.local"
    smtp_from_name: str = "RH-Talent.net"
    smtp_use_tls: bool = True
    # Sin límite propio, un host SMTP inalcanzable cuelga el connect() hasta
    # el timeout del job del cron (arq), tumbando el lote completo de todos
    # los tenants en vez de solo marcar ese mensaje como failed.
    smtp_timeout_seconds: float = 15.0

    # Acceso del candidato por enlace mágico (JWT propio, fuera de Keycloak).
    candidate_jwt_secret: str = "dev-candidate-jwt-secret-change-me"
    candidate_jwt_ttl_minutes: int = 15
    candidate_portal_base_url: str = "http://localhost:5173/portal"

    # Verificación de correo al alta de un usuario (RH/interviewer/tenant_admin):
    # queda pendiente y deshabilitado en Keycloak hasta canjear este enlace.
    email_verification_ttl_hours: int = 48
    email_verification_base_url: str = "http://localhost:5173/verify-email"

    # str en vez de list[str]: pydantic-settings exige JSON array estricto
    # para campos list, y paneles como Railway no dejan escribir
    # ["a", "b"] limpio en su UI de env vars. Aceptamos JSON array o CSV
    # plano ("https://a.com,https://b.com") y parseamos en cors_origins_list.
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if raw.startswith("["):
            return json.loads(raw)
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @field_validator("database_url", "database_admin_url")
    @classmethod
    def _normalize_db_url(cls, v: str | None) -> str | None:
        return _force_asyncpg(v) if v else v

    # Hardening (Fase 11). Los flags existen para poder apagarlos en la
    # suite de tests; en despliegues reales van encendidos.
    audit_enabled: bool = True
    audit_log_retention_days: int = 30
    rate_limit_enabled: bool = True

    def default_secrets_in_use(self) -> list[str]:
        """Secretos con su valor de desarrollo. Fuera de dev, arrancar así
        es un error de despliegue y la app se niega a levantar."""
        defaults = {
            "candidate_jwt_secret": "dev-candidate-jwt-secret-change-me",
            "keycloak_admin_client_secret": "dev-api-secret",
            "s3_secret_key": "minioadmin",
        }
        return [name for name, value in defaults.items() if getattr(self, name) == value]

    @property
    def keycloak_jwks_url(self) -> str:
        return (
            f"{self.keycloak_server_url}/realms/{self.keycloak_realm}"
            "/protocol/openid-connect/certs"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
