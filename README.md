# RH-Talent.net

Plataforma SaaS multi-tenant para automatizar reclutamiento y selección de personal con IA, evaluaciones psicométricas, pruebas técnicas y workflows configurables.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Alembic, arq (worker asíncrono)
- **Frontend:** React + Vite, TypeScript, TailwindCSS, React Query
- **Infra:** PostgreSQL 16, Redis 7, Keycloak 26, MinIO — todo vía Docker Compose

## Quickstart

```bash
cp .env.example .env   # (ya existe uno con valores dev)
docker compose up -d --build
```

Espera a que Keycloak importe el realm (~1 min la primera vez).

| Servicio | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API (OpenAPI) | http://localhost:8000/docs |
| Keycloak (admin: `admin`/`admin`) | http://localhost:8081 |
| MinIO Console (`minioadmin`/`minioadmin`) | http://localhost:9001 |

## Usuarios de prueba (realm `rh-connect`)

| Usuario | Contraseña | Rol | Tenant |
|---|---|---|---|
| `superadmin` | `admin123` | super_admin | — (plataforma) |
| `tenantadmin` | `admin123` | tenant_admin | `00000000-…-0001` |
| `rh1` | `admin123` | rh | `00000000-…-0001` |

Abre http://localhost:5173 → redirige al login de Keycloak → entra con cualquiera → la pantalla inicial muestra el perfil devuelto por `GET /api/v1/me` (identidad, roles y tenant extraídos del JWT).

## Endpoints (Fase 2)

| Método y ruta | Rol | Descripción |
|---|---|---|
| `GET/POST /api/v1/admin/plans`, `PATCH /api/v1/admin/plans/{id}` | super_admin | Planes de suscripción |
| `GET/POST /api/v1/admin/tenants`, `GET/PATCH /api/v1/admin/tenants/{id}` | super_admin | Empresas (alta, suspensión, plan, vencimiento) |
| `POST /api/v1/admin/tenants/{id}/admins` | super_admin | Crea Administrador Tenant (Keycloak + BD) |
| `GET/POST /api/v1/users`, `GET/PATCH/DELETE /api/v1/users/{id}` | tenant_admin | Usuarios RH/entrevistadores de la propia empresa |
| `POST /api/v1/users/{id}/reset-password` | tenant_admin | Restablece contraseña vía Keycloak |

`DELETE` es baja lógica (status `inactive` + deshabilitado en Keycloak); no hay borrado físico.

## Endpoints (Fase 3)

| Método y ruta | Rol | Descripción |
|---|---|---|
| `POST /api/v1/vacancies` | tenant_admin; rh con permiso `can_create_vacancies` | Alta de vacante (nace en `draft`) |
| `GET /api/v1/vacancies[?status=&assigned_recruiter_id=]` | tenant_admin, rh | Listado con filtros |
| `PATCH /api/v1/vacancies/{id}` | tenant_admin | Edición, cambio de status, asignación de reclutador |
| `POST /api/v1/candidates` | tenant_admin, rh | Registro en vacante **abierta** (email único por vacante) |
| `GET /api/v1/candidates[?vacancy_id=&state=]` | tenant_admin, rh | Listado con filtros |
| `POST /api/v1/candidates/{id}/transition` | tenant_admin, rh | Cambio de estado validado por la máquina de estados |
| `GET /api/v1/candidates/{id}/history` | tenant_admin, rh | Historial de transiciones (append-only) |
| `POST/GET /api/v1/candidates/{id}/notes` | tenant_admin, rh | Comentarios internos |

**Máquina de estados**: `new → invited → psychometric_pending → psychometric_done → technical_exam → hr_interview → technical_interview → job_offer → hired`. Solo avance (se pueden saltar etapas), `rejected` desde cualquier estado activo, `hired` solo desde `job_offer`; `hired`/`rejected` son terminales. El motor de workflow (Fase 4) restringirá según el flujo por vacante.

### Migraciones y seed

```bash
make migrate   # alembic upgrade head (dentro del contenedor)
make seed      # plan Starter + tenant demo + perfiles de tenantadmin/rh1
```

### Multi-tenant: doble capa

1. **Repositorios** filtran por `tenant_id` explícitamente.
2. **Row Level Security**: cada request fija `app.current_tenant` (o `app.bypass_rls` para super_admin) como GUC transaction-local; las políticas de Postgres bloquean cualquier fila de otro tenant. La app se conecta con el rol `rhconnect_app` (sin superusuario) — los superusuarios ignoran RLS.

## Verificación por curl (sin navegador)

```bash
TOKEN=$(curl -s -X POST http://localhost:8081/realms/rh-connect/protocol/openid-connect/token \
  -d grant_type=password -d client_id=rh-connect-web \
  -d username=rh1 -d password=admin123 | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s http://localhost:8000/api/v1/me -H "Authorization: Bearer $TOKEN"
```

## Tests backend

```bash
cd backend
pip install -e ".[dev]"
pytest
```

## Estructura

- `backend/app/core/` — config, seguridad (validación JWT Keycloak), logging, manejo de errores
- `backend/app/db/` — sesión async, base declarativa; `backend/alembic/` — migraciones
- `backend/app/modules/<dominio>/` — router → service → repository por bounded context
- `backend/app/worker/` — worker arq (tareas de IA, OCR, mensajería en fases posteriores)
- `frontend/src/features/<módulo>/` — UI por módulo; `src/auth/` — integración keycloak-js
- `infra/keycloak/realm-export.json` — realm con roles, clients y usuarios de prueba

## Notas dev

- `docker-compose.override.yml` monta el código con hot-reload (uvicorn `--reload`, Vite dev server).
- Direct Access Grants está habilitado en `rh-connect-web` **solo para dev** (curl del ejemplo); deshabilitar en producción.
- El claim `tenant_id` viaja en el JWT vía user attribute + protocol mapper directo en el client `rh-connect-web`.
- Postgres se publica en el host en el puerto **5433** (el 5432 suele estar ocupado por un Postgres nativo de Windows).
- El realm habilita "unmanaged attributes" (user profile) — sin eso, Keycloak 24+ descarta el atributo `tenant_id` al crear usuarios por Admin API.
- El service account de `rh-connect-api` tiene roles `manage-users`, `view-users`, `view-realm` (realm-management) para aprovisionar usuarios.
