# RH-Talent.net — Estado del Proyecto

> Última actualización: 2026-07-04 · Fases completadas: **1-11 de 11 — plan completo**. Queda solo deuda técnica menor (§5).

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

### Fase 6 — IA: análisis de CV, exámenes técnicos, consumo por tenant ✅
- Migración `0005`: `technical_exam`, `exam_result`, `tenant_usage_metric` + RLS, y `ALTER TYPE token_purpose ADD VALUE 'technical_exam'`.
- **Puerto LLM** (`app/modules/ai/llm.py`): Protocol + impl **Gemini API** (SDK `google-genai`, decisión revertida 2026-07-04: antes Claude/`anthropic`, ahora Gemini para reportes/cuestionarios). Structured outputs (`response_schema` + `response_mime_type=application/json`) → JSON garantizado; el JSON Schema interno se convierte al subset OpenAPI de Gemini (`_to_gemini_schema`: uniones de tipo → `nullable`, sin `additionalProperties`). PDFs/imágenes como `Part.from_bytes` nativo. Sin `GEMINI_API_KEY` los jobs fallan con error claro, el resto funciona. Prompts versionados en archivos (`ai/prompts/*_v1.md`, `string.Template`); la versión usada queda registrada.
- **Email real** (`app/modules/messaging/adapters.py`): `SmtpMessageSender` (SDK `aiosmtplib`) entrega EMAIL vía SMTP; WhatsApp/SMS siguen solo-log (sin proveedor contratado). Sin `SMTP_HOST` el factory cae a `LoggingMessageSender` (dev), el resto funciona.
- **Cola** (`ai/queue.py`, puerto `JobQueuePort` sobre arq/Redis): la IA nunca corre en el request. Tasks del worker: `analyze_candidate_cv`, `generate_technical_exam`, `grade_exam_result` (cada una abre transacción con GUC RLS del tenant).
- **Análisis de CV** (`ai/service.py`): toma el último CV PDF del expediente, lo manda con el contexto de la vacante y llena `ai_summary`/`ai_match_score`/`ai_match_explanation`. Se encola al subir un CV PDF, vía `POST /candidates/{id}/ai-analysis`, y su resultado completa el bloque `ai_analysis` del workflow.
- **Ejecutor `ai_analysis` del workflow**: el paso automático ya NO se auto-completa — queda activo esperando el análisis; al terminar, `complete_matching_step` lo completa respetando `min_match_score` (score menor = queda activo, decide RH). Si el candidato ya traía score al activarse, se resuelve en línea. `complete_matching_step` generalizado con `passing_key` (lo usan psicométrico, examen y análisis IA); el portal ya lo reutiliza (se eliminó el duplicado).
- **Exámenes técnicos** (`app/modules/exams/`): `POST /vacancies/{id}/technical-exams` crea en `generating` y encola; el worker genera con IA (mezcla ~80% opción múltiple / ~20% abiertas con guía), valida con schema Pydantic estricto (`questions.py`) y deja `ready` o `failed` con detalle. RH ve preguntas completas (`GET /technical-exams/{id}`); archivo con `/archive`.
- **Asignación y aplicación**: `POST /candidates/{id}/technical-exams` congela snapshot, genera enlace mágico (`token_purpose=technical_exam`) y mueve a `technical_exam`; `/cancel` revoca. Portal candidato: `GET/POST /candidate-portal/technical-exam[/answers]` — preguntas sin respuestas correctas ni guías, nunca el score. MC se califica determinista en línea (sin abiertas queda `graded` al instante); con abiertas queda `submitted` y el worker califica con IA (crédito parcial, feedback por pregunta en `grading_detail`). Score normalizado 0-100. Al calificar: completa el paso `technical_exam` del workflow (con `passing_score`) y corren reglas.
- **Reglas**: nuevo campo `technical_exam_score` (último examen calificado) en la whitelist; el portal ahora valida que el purpose del token coincida con el recurso.
- **Consumo IA**: una fila en `tenant_usage_metric` por llamada (operación, modelo, versión de prompt, tokens); `GET /api/v1/ai/usage` (tenant_admin) agrega por operación. Base para límites por plan.

### Fase 7 — Entrevistas ✅
- Migración `0006`: `interview`, `interview_evaluation` + RLS. Módulo `app/modules/interviews/`.
- **Agenda** (tenant_admin/RH): `POST /candidates/{id}/interviews` (tipo `hr|technical`, fecha, duración, `meeting_provider` google_meet/teams/zoom/other + `meeting_url` — crear la reunión vía API del proveedor exige OAuth por tenant: diferido, el enlace lo pega quien agenda), listado por candidato, `PATCH` reagenda (solo `scheduled`), `/cancel`, `/no-show`. Agendar mueve al candidato a `hr_interview`/`technical_interview` si venía antes.
- **Rol `interviewer` activado**: `GET /interviews/mine` (su agenda), `GET /interviews/{id}` (solo las suyas; staff ve todas — 404 uniforme para no revelar), `POST /interviews/{id}/evaluation`. Sigue sin acceso a candidatos/expediente.
- **Evaluación estructurada**: criterios libres con puntaje 1-5 (`scores` JSONB validado) + recomendación (`strong_yes…strong_no`) + fortalezas/debilidades/comentarios. `overall_score` = promedio normalizado 0-100 (comparable con psicométrico/examen). Una evaluación por evaluador por entrevista (unique); varios evaluadores permitidos. Evaluar marca la entrevista `completed`.
- **Ejecutor del bloque `interview` del workflow**: la evaluación completa el paso activo SOLO si su `interview_type` coincide con el tipo de la entrevista evaluada (evaluar la de RH no completa el paso de la técnica); luego corren reglas `state_changed`.

### Fase 8 — Mensajería ✅
- Migración `0007`: `message_template`, `message` + RLS. Módulo `app/modules/messaging/`.
- **Outbox transaccional**: los mensajes se crean `queued` en la MISMA transacción que los origina (manual/workflow/regla) y el cron del worker (`deliver_queued_messages`, cada minuto) los entrega vía puerto `MessageSenderPort` (Protocol; impl dev = `LoggingMessageSender` que solo loguea — SMTP/WhatsApp/SMS se conectan ahí sin tocar el resto). Fallo de entrega → `failed` con detalle, sin reintento automático; todo queda en el expediente.
- **Plantillas** (`/api/v1/message-templates`, administra tenant_admin, RH consulta): `code` único por tenant (lo referencian bloques y reglas), canal email/whatsapp/sms, `$variables` de `string.Template` con `safe_substitute` (base: `candidate_name`, `candidate_email`, `vacancy_title`; extras del caller, ej. `magic_link`).
- **Expediente**: `POST /candidates/{id}/messages` (plantilla+variables o ad-hoc canal+body) y `GET` del historial. Destinatario congelado al encolar (email/whatsapp/phone según canal); sin contacto → 400.
- **Ejecutores reales conectados**: bloque `send_message` del workflow encola al activarse (plantilla inexistente o sin contacto NO rompe el flujo: queda anotado en el paso); acción `send_message` de reglas encola (outcome `success`/`skipped` en bitácora) — se acabó el stub de la Fase 4.

### Fase 9 — Dashboard, Reportes, Ranking ✅
- Migración `0008`: `candidate_ranking_snapshot` + RLS y `ALTER TYPE ai_operation ADD VALUE 'ranking_explanation'`. Módulo `app/modules/analytics/`.
- **Dashboard** (tenant_admin/RH, SQL de agregación sobre `candidate_state_history` — para eso es append-only): `GET /analytics/funnel[?vacancy_id]` (candidatos por etapa actual), `GET /analytics/stage-times[?vacancy_id]` (días promedio por etapa vía LEAD sobre el historial; el registro ya escribe la fila inicial `new`), `GET /analytics/overview` (vacantes abiertas, candidatos activos, hired/rejected, días promedio a contratación).
- **Pesos de ranking** configurables en `tenant.settings.ranking_weights` (default 40 ai_match / 30 psychometric / 20 technical_exam / 10 interview): `GET/PUT /analytics/ranking-weights` (PUT solo tenant_admin). No exigen sumar 100.
- **Ranking** `GET /vacancies/{id}/ranking`: componentes por candidato (ai_match_score, último psicométrico completado, último examen calificado, promedio de evaluaciones de entrevista) con total que **renormaliza los pesos sobre los componentes ya evaluados** (lo no evaluado no castiga como 0); sin componentes → total None, al final. Excluye rechazados.
- **Snapshot** `POST /vacancies/{id}/ranking/snapshot`: congela corrida (filas comparten `snapshot_id`, con pesos y componentes usados) y encola `explain_ranking` — el worker genera la explicación IA de TODA la corrida en una sola llamada (structured outputs, prompt `ranking_explanation_v1`, métrica de consumo). `GET .../ranking/snapshot` devuelve el último con explicaciones.

### Fase 10 — OCR + Proctoring ✅
- Migración `0009`: `proctoring_session`, `proctoring_event` + RLS, `exam_result.scan_object_key`, `ALTER TYPE ai_operation ADD VALUE 'exam_ocr'`. Módulo `app/modules/proctoring/`; bucket `proctoring-evidence` vía `get_proctoring_storage()` (`MinioStorage` ahora parametrizado por bucket).
- **Proctoring** (portal, JWT del examen): `POST /candidate-portal/proctoring/start` (una activa por examen pendiente), `/events` (el frontend reporta tipos; la **severidad la fija el backend** — tab_switch/paste/fullscreen_exit=medium, window_blur=low, face_missing/multiple_faces/forbidden_device=high), `/events/{id}/evidence` (PNG/JPEG ≤2 MB a MinIO). **Índice de integridad** = 100 − penalizaciones (low 2 / medium 5 / high 12, piso 0); se congela al enviar el examen (el submit cierra la sesión). Staff: sesiones por candidato, detalle con eventos e índice en vivo, URL presignada de evidencia.
- **OCR de exámenes en papel**: `POST /candidates/{id}/technical-exams/{result_id}/scan` (PDF/PNG/JPEG ≤10 MB, solo `pending`) guarda el escaneo y encola `ocr_exam_scan`; el worker transcribe con Claude vision (prompt `exam_ocr_v1`, PDF como documento nativo / imagen como bloque image — `LLMPort` ganó soporte de imágenes) contra el snapshot de preguntas SIN respuestas correctas, valida y pasa a `submitted` + calificación por la misma ruta del portal (workflow/reglas incluidos). Respuestas ilegibles/incompletas → sigue `pending`, RH re-sube. `run_exam_grading` ya no llama al LLM si no hay abiertas.

### Fase 11 — Hardening ✅
- Migración `0010`: **`audit_log`** append-only, sin FK a tenant (la bitácora sobrevive limpiezas; operaciones de plataforma con `tenant_id NULL`). RLS por comando: SELECT tenant o bypass; **INSERT solo bypass** (el único camino de escritura es el middleware); sin UPDATE/DELETE ni en GRANT ni en políticas.
- **Middleware de auditoría** (`app/core/audit.py`): registra todo request mutante (POST/PUT/PATCH/DELETE bajo `/api/`) con actor, tenant, IP y status. El actor lo depositan las dependencias de auth en `request.state.audit_actor` (staff Keycloak = `user`, portal = `candidate`, sin credenciales = `anonymous`) — el middleware no re-verifica tokens. Un fallo al escribir la bitácora nunca tumba la respuesta. Consulta: `GET /api/v1/audit-log` (solo tenant_admin, paginado).
- **Rate limiting** (`app/core/ratelimit.py`): ventana fija por IP sobre Redis (INCR+EXPIRE), como dependencia FastAPI en los endpoints públicos del portal: general 120/min, `/exchange` 10/min (anti fuerza bruta de tokens). 429 con formato de error uniforme y `retry_after_seconds`. **Fail-open** si Redis cae (se loguea). Respeta `X-Forwarded-For` (primer hop).
- **Firma de archivos** (`app/core/uploads.py`): magic bytes contra el content-type declarado (PDF/PNG/JPEG/DOC/DOCX) conectado en los 3 uploads: documentos de candidato, escaneo de examen (OCR) y evidencia de proctoring. Un .exe renombrado a .pdf → 400.
- **Headers de seguridad** en toda respuesta (`app/core/headers.py`): `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- **Guard de secretos**: con `ENVIRONMENT != dev`, la app se niega a arrancar si `candidate_jwt_secret`, `keycloak_admin_client_secret` o `s3_secret_key` traen su valor de desarrollo.
- Flags `audit_enabled` / `rate_limit_enabled` en settings — existen para apagarlos en la suite de tests (el conftest los apaga; los tests dedicados los reactivan parcheando Settings); en despliegues van encendidos.

### Estado de verificación
- **116 tests** en verde (unit + integración contra Postgres real con Keycloak/storage/cola/LLM fakes), incluyendo Fase 11: firma de archivos (exe renombrado → rechazo), rate limit (bloquea al límite, fail-open sin Redis, flag off), headers, secretos default, middleware de auditoría (mutante escribe fila, GET no, anónimo queda `anonymous`, tenant_admin solo ve su bitácora, RH 403). `ruff` y `mypy --strict` limpios. Migraciones `0003`-`0010` aplicadas y RLS verificado.
- Fase 11 verificada en vivo contra el compose: headers presentes en `/health`, `/exchange` devuelve 429 al request 11 del minuto, las filas de auditoría aparecen en `audit_log` (con los 429 incluidos) y `pg_policy` muestra solo `audit_log_select` + `audit_log_insert`.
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
8. **`pip install .` (sin `-e`) en el Dockerfile copiaba `app` a site-packages**: los console scripts (`uvicorn`, `arq`) no llevan el cwd en `sys.path`, así que importaban esa copia congelada de la imagen y NO el bind mount — el "hot reload" recargaba código viejo (síntoma: el worker registraba funciones que ya no existían en el repo). Fix: `pip install -e .`. Si un contenedor ejecuta código que no está en disco, sospechar de esto y de `__pycache__`.

---

## 5. Deuda técnica pendiente (plan de 11 fases completo)

### Deuda técnica menor acumulada
- Frontend: solo login + perfil; no hay UI de tenants/users/vacantes/candidatos (se decidió priorizar backend; construir UI por feature cuando toque).
- Deshabilitar Direct Access Grants del client web en producción (habilitado solo para pruebas curl en dev).
- Adapters reales de mensajería (SMTP/WhatsApp/SMS): en dev entrega `LoggingMessageSender`; se conectan implementando `MessageSenderPort`.
- Crear reuniones vía API de Meet/Teams/Zoom exige OAuth por tenant (diferido); hoy el enlace lo pega quien agenda.
- Sin retención/archivado de `audit_log` (crece indefinidamente; definir política cuando haya volumen real).
- Rate limiting solo cubre el portal público; los endpoints staff quedan tras Keycloak (añadir límites ahí si algún tenant abusa).
- El ER completo de referencia (todas las entidades futuras) está en la conversación de la Fase 0; las memorias del proyecto (`rh-connect-project`, `rh-connect-decisions`) guardan las decisiones clave.

---

## 6. Para retomar en una sesión nueva

El plan de 11 fases está completo. Para trabajo nuevo (UI del frontend, adapters de mensajería, deuda de §5), basta con nombrarlo. Contexto mínimo que el asistente ya tiene en memoria persistente: fases completadas, decisiones de arquitectura, gotchas. Este archivo es la referencia humana; ante conflicto, manda lo que está en el código.
