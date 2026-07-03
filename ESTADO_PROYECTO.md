# RH-Connect — Estado del Proyecto

> Última actualización: 2026-07-03 · Fases completadas: **1-5** de 11 · Siguiente: **Fase 6 (IA)**

Plataforma SaaS multi-tenant para automatizar reclutamiento y selección con IA, evaluaciones psicométricas, pruebas técnicas y workflows configurables. La IA recomienda; la decisión de contratación siempre es humana.

---

## 1. Stack y arquitectura

| Capa | Tecnología |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic |
| Worker | **arq** (asyncio nativo; se eligió sobre Celery por coherencia con el stack async) |
| Frontend | React + Vite, TypeScript strict, TailwindCSS v4, React Query, keycloak-js (PKCE) |
| Base de datos | PostgreSQL 16 (multi-tenant con Row Level Security) |
| Identidad | Keycloak 26 (realm `rh-connect`) |
| Storage | MinIO (S3) — aprovisionado, aún sin uso |
| Infra dev | Docker Compose (7 servicios), hot-reload vía `docker-compose.override.yml` |

**Monolito modular** por bounded contexts: cada módulo en `backend/app/modules/<dominio>/` con `router → service → repository`, más `models.py`, `schemas.py`, `exceptions.py` propios. Errores API con formato uniforme `{"error":{"code","message","details"}}`. Entidades en inglés en código; español solo en UI/mensajes.

### Decisiones de arquitectura confirmadas (no re-discutir)

1. **Multi-tenant doble capa**: repositorios filtran por `tenant_id` explícito + RLS en Postgres como defensa en profundidad. Cada request fija GUC transaction-local: `app.current_tenant` (sesiones tenant) o `app.bypass_rls` (super_admin). La app conecta como rol **`rhconnect_app` sin superusuario** (los superusuarios ignoran RLS); Alembic migra con `DATABASE_ADMIN_URL`.
2. **Acceso candidato** (pendiente de implementar, Fase 5): JWT propio firmado por el backend vía enlace mágico, FUERA de Keycloak; tabla `candidate_access_token` con hash del token.
3. **Workflow** (Fase 4): plantilla versionada + snapshot inmutable en `workflow_instance` por candidato — editar plantilla no rompe procesos en curso.
4. **PKs**: UUID en todas las tablas.
5. Claims custom de Keycloak (`tenant_id`, audience) van como **protocolMappers directos en el client** `rh-connect-web`, no en client scopes custom.

---

## 2. Qué está hecho

### Fase 1 — Setup e infraestructura ✅
- Monorepo `backend/` + `frontend/` + `infra/` + compose con: postgres, redis, keycloak (realm auto-importado), minio (+ init de buckets), backend, worker arq, frontend.
- Núcleo backend: config (`pydantic-settings`), logging JSON (`structlog`), jerarquía de excepciones + handlers globales, validación JWT contra JWKS con cache y refresh por rotación (`app/core/security/keycloak.py`), dependencias `get_current_user` / `require_role()` / `CurrentTenantId`.
- Frontend: login Keycloak (Authorization Code + PKCE), refresh automático, `AuthContext`, `ProtectedRoute` por rol, axios con interceptor de token, HomePage que muestra `GET /api/v1/me`.
- Realm con roles `super_admin`, `tenant_admin`, `rh`, `interviewer`; client público `rh-connect-web` (PKCE) y confidencial `rh-connect-api` (service account con `manage-users`, `view-users`, `view-realm`).

### Fase 2 — Tenants y Users ✅
- Modelos + migración `0001`: `subscription_plan`, `tenant`, `app_user` (con check `super_admin ⇔ tenant_id IS NULL`) + políticas RLS + rol `rhconnect_app`.
- Endpoints plataforma (super_admin): CRUD de planes y empresas, alta de Administrador Tenant.
- Endpoints tenant (tenant_admin): CRUD de usuarios RH/entrevistadores, reset de contraseña, baja lógica (`DELETE` = inactive + disable en Keycloak).
- Aprovisionamiento dual: Keycloak Admin API (`app/core/keycloak_admin.py`, autenticado por client_credentials) + fila en BD, con rollback en Keycloak si la BD falla. El servicio depende del puerto `IdentityAdminPort` (Protocol) — testeable con fake.
- Sesiones DB por request: `TenantScopedSession` y `PlatformSession` en `app/db/session.py` (transacción por request; repos solo hacen `flush`).

### Fase 3 — Vacantes, Candidatos, máquina de estados ✅
- Migración `0002`: `vacancy`, `candidate`, `candidate_state_history` (append-only), `candidate_note` + RLS.
- Vacantes: todos los campos del spec; ciclo `draft → open → paused → closed/cancelled`. Crear: tenant_admin siempre, RH solo con permiso fino **`can_create_vacancies`** (JSONB `permissions` de `app_user`, otorgado vía `PATCH /users/{id}`). Editar/asignar reclutador: tenant_admin.
- Candidatos: registro solo en vacantes abiertas, único por (vacancy, email), expediente con campos IA reservados (`ai_summary`, `ai_match_score`, `ai_match_explanation` — se llenan en Fase 6).
- Máquina de estados (`app/modules/candidates/state_machine.py`): `new → invited → psychometric_pending → psychometric_done → technical_exam → hr_interview → technical_interview → job_offer → hired`; solo avance (saltar etapas permitido), `rejected` desde cualquier activo, `hired` solo desde `job_offer`, terminales inmutables.
- Transiciones vía `POST /candidates/{id}/transition` con comentario; historial con autor y trigger (`manual|workflow|rule`). Notas internas por candidato.
- Dependencia `CurrentAppUser` (`app/modules/users/dependencies.py`): perfil de BD del usuario autenticado, para permisos finos y autoría.

### Fase 4 — Motor de Workflow por bloques + Motor de Reglas ✅
- Migración `0003`: `workflow_template`, `workflow_template_block`, `workflow_instance`, `workflow_instance_step`, `rule`, `rule_execution_log` + RLS en las 6, y columna `vacancy.workflow_template_id` (FK `SET NULL`).
- **Plantillas** (`app/modules/workflows/`): ciclo `draft → published → archived`. Solo borradores se editan; publicada = inmutable; `POST /{id}/new-version` clona (bloques incluidos) como borrador `version+1`. Publicar exige ≥1 bloque. Endpoints en `/api/v1/workflow-templates` (administra tenant_admin, RH consulta); bloques se reemplazan en lista completa vía `PUT /{id}/blocks` (la posición la da el orden del arreglo).
- **Catálogo tipado de bloques** (`blocks.py`): 12 tipos (`cv_reception`, `ai_analysis`, `send_message`, `psychometric_test`, `technical_exam`, `interview`, `document_request`, `evaluation_capture`, `reference_check`, `job_offer`, `hiring`, `rejection`), cada uno `automatic|manual`, con `config` JSONB validada por schema Pydantic propio (`extra="forbid"`) y mapeo a estados del candidato al activarse/completarse (ej. `interview` dispara `hr_interview` o `technical_interview` según config).
- **Motor** (`engine.py`): al registrar candidato en vacante con plantilla se crea instancia con **snapshot inmutable** + pasos materializados. `POST /candidates/{id}/workflow/advance` completa el paso manual activo y encadena automáticos (hoy se auto-completan; sus ejecutores reales llegan en Fases 5-8); `/skip` salta sin efecto en el embudo; `GET .../workflow` devuelve instancia+pasos. Transiciones con trigger `workflow`; etapas ya alcanzadas se omiten sin error; estado terminal marca pasos restantes como `skipped` y completa la instancia.
- **Motor de reglas** (`app/modules/rules/`): condición JSONB (árbol `all`/`any`, hojas `{field, op, value}` con whitelist `state|source|vacancy_id|ai_match_score|days_in_state`) → acción tipada (`transition_state`, `advance_workflow`, `send_message` — stub que registra `skipped` hasta la Fase 8). CRUD en `/api/v1/rules` (solo tenant_admin) + `GET /{id}/executions`.
- Evaluación: reglas `state_changed` corren tras cada transición **manual** (las trigger `rule`/`workflow` no re-disparan: sin cascadas); reglas `schedule` corren en cron horario de arq (`app/worker/cron.py`, un tenant por transacción con su GUC RLS). **Dedupe: cada regla se ejecuta a lo más una vez por candidato** (marca = `rule_execution_log`). Un error en una regla se registra como outcome `error` y no tumba el request.

### Fase 5 — Biblioteca Psicométrica + acceso candidato + storage/documentos ✅
- Migración `0004`: `psychometric_test`, `psychometric_result`, `candidate_access_token`, `document` + RLS, y `ALTER TYPE state_trigger ADD VALUE 'candidate'` (acción del propio candidato en el historial).
- **Biblioteca** (`app/modules/psychometrics/`): pruebas globales (`tenant_id NULL`, administra super_admin en `/api/v1/admin/psychometric-tests` con PlatformSession) y personalizadas por tenant (`/api/v1/psychometric-tests`; crea/edita tenant_admin, RH consulta y aplica; las globales son de solo lectura para el tenant — **RLS con políticas por comando**: SELECT permite `tenant_id IS NULL`, INSERT/UPDATE/DELETE no). Preguntas JSONB validadas por schema Pydantic (`scoring.py`, `extra="forbid"`): opciones con puntaje, score final normalizado 0-100.
- **Asignación** (`POST /candidates/{id}/psychometrics`): congela preguntas en el resultado (snapshot), genera **enlace mágico** y mueve al candidato a `psychometric_pending` si venía antes. El token en claro solo existe en esa respuesta (en BD, hash SHA-256); hasta la Fase 8 el RH envía el enlace por su cuenta. `/{result_id}/cancel` cancela y revoca los enlaces.
- **Portal del candidato** (`app/modules/candidate_portal/`, endpoints públicos `/api/v1/candidate-portal`, FUERA de Keycloak — decisión de arquitectura): `POST /exchange` canjea el enlace por un **JWT propio HS256 de 15 min** (`candidate_jwt_secret` en settings); cada request del portal re-verifica la fila del token (revocable de verdad). `GET /psychometric` da preguntas **sin puntajes**; `POST /psychometric/answers` exige todas respondidas, guarda score y dispara: transición `psychometric_done` (trigger `candidate`, sin autor), avance del paso `psychometric_test` del workflow (**ejecutor real conectado**; con `passing_score` en la config y score menor, el paso queda activo y decide RH) y reglas `state_changed`. El candidato nunca ve su score.
- **Reglas**: nuevo campo `psychometric_score` en la whitelist de condiciones (último resultado completado); la regla del spec "psicométrico > 80 → examen técnico" ya funciona end-to-end.
- **Storage + documentos**: puerto `StoragePort` (Protocol, mismo patrón que `IdentityAdminPort`) con impl MinIO (`app/core/storage.py`, cliente `minio` síncrono en threadpool; sube por endpoint interno y **firma URLs presignadas de 15 min contra `s3_public_endpoint_url`**). Tabla `document` (metadatos; binario en bucket `documents`). Endpoints: upload multipart (PDF/JPEG/PNG/Word, máx 10 MB, filename saneado), listado por candidato, `GET /documents/{id}/download` (URL presignada), DELETE. Deps nuevas: `minio`, `python-multipart`.
- Transición programática compartida extraída a `app/modules/candidates/transitions.py` (`apply_forward_transition`): la usan workflow engine, asignación psicométrica y portal — solo avanza, omite etapas ya alcanzadas.

### Estado de verificación
- **70 tests** en verde (unit + integración contra Postgres real con Keycloak falso y storage fake), incluyendo Fase 5: biblioteca global/tenant con permisos, flujo completo enlace mágico → canje → aplicación → score → estado/historial, revocación, ejecutor de workflow con y sin `passing_score`, regla sobre `psychometric_score`, documentos (upload/list/download/delete). `ruff` y `mypy --strict` limpios. Migraciones `0003`/`0004` aplicadas y RLS verificado en psql (incl. políticas por comando de `psychometric_test`).
- E2E manual verificado en vivo (Fase 3): alta de tenant → tenant admin → usuario RH → login → vacante → candidato → embudo completo hasta `hired` → historial. Aislamiento cross-tenant y RLS comprobados con psql.

---

## 3. Cómo levantar y probar

```bash
docker compose up -d --build     # 7 servicios; primera vez tarda
make migrate                     # alembic upgrade head
make seed                        # plan Starter + tenant demo + perfiles tenantadmin/rh1
```

| Servicio | URL |
|---|---|
| Frontend | http://localhost:5173 |
| API / OpenAPI | http://localhost:8000/docs |
| Keycloak (admin/admin) | http://localhost:8081 |
| MinIO console (minioadmin/minioadmin) | http://localhost:9001 |
| Postgres (host) | localhost:**5433** — user `rhconnect`/`rhconnect` |

**Usuarios de prueba** (pass `admin123`): `superadmin` (plataforma), `tenantadmin` y `rh1` (tenant demo `00000000-0000-0000-0000-000000000001`).

**Tests**: `cd backend && pip install -e ".[dev]" && pytest` (integración usa Postgres del compose en :5433; se salta si no está arriba).

---

## 4. Gotchas del entorno (costaron debugging; no repetir)

1. **Puerto 5432 del host ocupado** por un Postgres nativo de Windows → el contenedor publica en **5433**.
2. **Keycloak 24+ descarta atributos unmanaged** al crear usuarios por Admin API → el realm-export incluye componente user-profile con `unmanagedAttributePolicy: ENABLED`. Sin eso, el claim `tenant_id` no llega al token.
3. Al importar realm, **no sobreescribir `defaultClientScopes`** del client: se pierde el scope `basic` y el token sale sin `sub`.
4. `kcadm -s 'attributes.x=["v"]'` guarda los corchetes como texto literal — pasar el valor sin corchetes.
5. **FastAPI 0.139**: modelo Pydantic en `Query()` no se puede mezclar con query params sueltos en el mismo endpoint (422 espurio) → usar modelos de filtro que extienden `PageParams` (ej. `CandidateFilterParams`).
6. Métodos llamados `list` en repos/servicios sombrean al builtin en anotaciones posteriores → `from __future__ import annotations` + `builtins.list` en retornos.
7. Re-importar el realm requiere: `docker compose stop keycloak` → `DROP/CREATE DATABASE keycloak` → `start` (el import solo corre si el realm no existe).

---

## 5. Qué falta (Fases 6-11)

### ▶ Fase 6 — SIGUIENTE: IA
- `app/modules/ai/`: cliente Gemini API, prompts versionados en archivos, análisis de CV → llenar `ai_summary`/`ai_match_score`/`ai_match_explanation` del candidato (columnas ya existen), generación de exámenes técnicos (20-30 preguntas), evaluación automática de respuestas. Todo en cola arq, nunca en el request.
- Insumos ya listos de fases previas: el CV vive en `document` (doc_type `cv`, binario en MinIO vía `StoragePort`); el bloque `ai_analysis` del workflow (config `min_match_score`) espera su ejecutor real; el campo `ai_match_score` ya es condicionable en reglas.
- `technical_exam`, `exam_result`, `tenant_usage_metric` (consumo IA por tenant).

### Fase 7 — Entrevistas
- `interview`, `interview_evaluation`; integración Meet/Teams/Zoom; captura estructurada (scores 1-5 + recomendación). Aquí se activa el rol `interviewer` (hoy solo existe y está bloqueado de candidatos).

### Fase 8 — Mensajería
- `message`, `message_template`; adapters email/WhatsApp/SMS (patrón ya definido: Protocol como puerto, igual que `IdentityAdminPort`). Todo envío queda en el expediente.

### Fase 9 — Dashboard, Reportes, Ranking
- Embudo y tiempos por etapa salen de `candidate_state_history` (por eso es append-only). Ranking ponderado configurable en `tenant.settings` (default 40/30/20/10) + `candidate_ranking_snapshot` con explicación IA.

### Fase 10 — OCR + Proctoring
- `proctoring_session`/`proctoring_event`, índice de integridad; OCR de exámenes escaneados (evidencias a MinIO, bucket `proctoring-evidence` ya creado).

### Fase 11 — Hardening
- `audit_log` (tabla diseñada en el ER, no creada), rate limiting, sanitización de uploads, revisión de seguridad, más cobertura de tests, documentación final.

### Deuda técnica menor acumulada
- Frontend: solo login + perfil; no hay UI de tenants/users/vacantes/candidatos (se decidió priorizar backend; construir UI por feature cuando toque).
- Deshabilitar Direct Access Grants del client web en producción (habilitado solo para pruebas curl en dev).
- El ER completo de referencia (todas las entidades futuras) está en la conversación de la Fase 0; las memorias del proyecto (`rh-connect-project`, `rh-connect-decisions`) guardan las decisiones clave.

---

## 6. Para retomar en una sesión nueva

Decir: **"continúa con la Fase 4"**. Contexto mínimo que el asistente ya tiene en memoria persistente: fases completadas, decisiones de arquitectura, gotchas. Este archivo es la referencia humana; ante conflicto, manda lo que está en el código.
