# Estado del Proyecto — Frontend RH-Talent.net

> Documento de continuidad. Si la sesión se cierra, retomar desde aquí.
> Última actualización: 2026-07-04 (F1-F12 implementadas, build+lint verdes; sin fases pendientes salvo hueco de `/admin/ai-usage`, que el backend no expone)

## Stack

- React 18 + Vite 6 + TypeScript 5.6 + Tailwind v4 (plugin `@tailwindcss/vite`)
- TanStack Query v5, React Router v6, keycloak-js 26, axios
- React Hook Form + Zod (formularios), Recharts (gráficas)
- Tipos generados del OpenAPI con `openapi-typescript` → `src/api/schema.d.ts`
  - Regenerar: `npm run gen:api` (lee `../documentacion backend.txt`)

## Decisiones de arquitectura (tomadas, no re-discutir)

1. **Split portal vs app interna en `main.tsx`**: si `location.pathname` empieza con `/portal`, se monta `PortalApp` SIN Keycloak; si no, `initKeycloak()` (login-required) y se monta app interna. Portal usa `portalApi` (axios aparte) con JWT de `POST /candidate-portal/exchange` guardado en `sessionStorage` (clave `portal_token`).
2. **Sesión expirada**: si el refresh falla, `authEvents` emite `session-expired`; `SessionExpiredOverlay` (en AppShell) muestra modal con botón que llama `keycloak.login()`. Interceptor de respuesta: 401 → mismo evento; 403 → toast.
3. **Roles**: enum backend `super_admin | tenant_admin | rh | interviewer`. Candidato NO es rol Keycloak (JWT propio del portal). `useCurrentUser()` deriva rol primario por precedencia super_admin > tenant_admin > rh > interviewer.
4. **Guards**: `<RequireRole roles={[...]}>` por rama de router; `<Can roles={[...]}>` para elementos puntuales. Sidebar generado desde `NAV_ITEMS` (config con roles), sin ifs en layout.
5. **API**: hooks de React Query por módulo en `src/features/<feature>/hooks/`, usando tipos de `schema.d.ts` (`components['schemas']['X']`). No fetches sueltos.
6. **Toasts**: `ToastProvider` propio (sin dependencia extra).

## Decisiones sobre huecos del Swagger (backend NO expone; no inventar)

| Hueco | Decisión |
|---|---|
| Analytics sin filtro de fechas | Dashboard SIN filtro de fechas por ahora. TODO backend: `date_from/date_to` en `/analytics/*` |
| `OverviewRead` sin conteos de evaluaciones/entrevistas | Cards solo con lo que existe (vacantes abiertas, candidatos, contratados, rechazados, días promedio) |
| Sin `GET /interviews` global | Página `/interviews` para RH pospuesta hasta endpoint. `/my-interviews` (entrevistador) sí, usa `/interviews/mine` |
| Sin `GET` de resultado de análisis IA | Panel IA muestra `ai_match_score` (CandidateRead) + `components` de RankingEntry. Explicación textual: TODO backend |
| Examen técnico sin PATCH | Ajuste = archivar + regenerar |
| Portal sin docs/confirmación entrevista/estado | Portal solo: exchange + psicométrico + examen técnico (+proctoring). Resto TODO backend |
| Reportes limitados | Solo funnel/stage-times/overview. Export CSV client-side |
| Audit-log sin filtros | Tabla paginada simple |
| Config de bloques de workflow sin schema por tipo expuesto en Swagger | Resuelto: `BlockFormModal` ahora arma el schema Zod y el sub-formulario específico por `block_type` (`features/workflows/blockConfigs.ts`, espejo manual de `CONFIG_SCHEMAS` en `backend/app/modules/workflows/blocks.py` — actualizar ambos si cambia uno). `send_message`/`psychometric_test` traen selects poblados desde `/message-templates` y `/psychometric-tests` (`hooks/useBlockConfigOptions.ts`) |
| Envío de mensajes desde expediente sin picker de plantillas en UI | `SendMessageRequest` soporta `template_code`, pero el tab Mensajes solo arma mensaje ad-hoc (canal+asunto+body); no hay endpoint de catálogo de plantillas consumido aún |
| Panel IA sin desglose/explicación textual | Solo se muestra `ai_match_score`; sin endpoint de explicación ni componentes por criterio (ver hueco #4 de Dashboard/Ranking) |
| `TestCreate/TestUpdate.questions` es `Dict[str, Any][]` sin schema fijo | Definimos localmente `PsychometricQuestion { text, category?, options[] }` (`features/psychometrics/types.ts`) como forma propia del constructor; el backend la acepta tal cual por ser JSON libre. No confundir con contrato del backend — es una convención nuestra |
| `ExamDetailRead.questions` y `ExamResultRead.grading_detail` son `Dict[str, Any][]` generados por IA, sin schema | Se muestran como JSON crudo (`ExamDetailModal`, `GradingDetailModal`) en vez de inventar un layout específico |
| `ExamCreate` no tiene `title` | El título del examen lo genera el backend; el formulario de generación solo pide `question_count` + `time_limit_minutes` |
| `RuleRead.condition`/`action` son `Dict[str,unknown]` (aunque `RuleCreate` sí tipa `ConditionLeaf\|ConditionGroup` y la unión de acciones) | El constructor de reglas solo edita condiciones simples: un `ConditionLeaf` suelto o un `ConditionGroup{all:[...]}` plano (AND de leaves). Si una regla existente tiene `any` o grupos anidados, se muestra aviso y guardar la sobrescribe con las filas del constructor — no hay editor visual para condiciones compuestas |
| `RuleEventType` incluye `schedule` además de `state_changed` | El constructor de reglas de esta fase solo soporta `state_changed` (no hay UI de configuración de cron/horario para reglas programadas) |
| Portal: forma de `questions` en `PsychometricView`/`TechnicalExamView` es `Dict[str,unknown][]` | `QuestionRenderer` (candidate-portal) lee de forma defensiva `text\|question\|prompt\|stem` + `options` (nuestra propia convención de F7 para psicométricas; para examen técnico es lo que la IA generó, forma desconocida) — si no reconoce nada, muestra el JSON crudo y deja responder en texto libre |
| Proctoring del portal sin cámara ni evidencia | `useProctoring` solo detecta `tab_switch`/`window_blur`/`fullscreen_exit`/`paste` vía eventos del navegador. No hay captura de rostro (`face_missing`/`multiple_faces`) ni subida de evidencia (screenshot) — requieren acceso a cámara y un mecanismo de captura, fuera de alcance de esta sesión |
| Claves de `answers` en `SubmitAnswersRequest`/`SubmitExamAnswersRequest` sin especificar | Se usa el índice de la pregunta como string (`"0"`, `"1"`, …), asumiendo que el backend calificador itera `questions` en el mismo orden que se sirvieron |
| Reportes: no hay endpoint agregado de exportación | `downloadCsv()` (`features/reports/utils/csv.ts`) arma el CSV client-side desde los datos ya cargados (funnel, tiempos por etapa, ranking) |
| No existe `/admin/ai-usage` en el Swagger (ningún método) | Se deja como `ComingSoonPage` en `PLACEHOLDER_ROUTES` de forma permanente; no hay nada que construir hasta que el backend exponga el endpoint |
| `GET /api/v1/users` no acepta filtro por `tenant_id` ni `role` (solo `page/size`) | `UserListPage` trae la página completa y filtra por rol client-side (mismo patrón que `useRecruiters`/`useCandidates`). Para `super_admin` esta pantalla depende de cómo el backend resuelva el tenant en su JWT (probablemente sin `tenant_id` → RLS puede devolver vacío); no se puede seleccionar tenant desde el frontend porque no hay parámetro para ello |
| `POST /admin/tenants/{id}/admins` no tiene contraparte `GET` para listar administradores ya creados de una empresa | `TenantDetailPage` solo permite crear administradores nuevos (fire-and-forget); no se puede ver el listado de los ya existentes |
| `TenantRead.settings` y `PlanRead.limits` son `Dict[str, Any]` sin schema fijo (a diferencia de `config` de bloques, aquí ni siquiera hay 12 formas conocidas que tipar) | Resuelto sin JSON crudo: `KeyValueEditor` (`shared/components/KeyValueEditor.tsx` + `shared/utils/keyValueJson.ts`) — filas clave-valor con tipo por fila (texto/número/sí-no/JSON, este último como escape hatch para valores anidados como `ranking_weights`). Usado en `TenantFormModal`/`PlanFormModal`; reutilizable para cualquier otro `Dict[str, Any]` sin schema que aparezca a futuro |

## Rutas (ver router.tsx como fuente de verdad)

Internas (Keycloak + AppShell): `/dashboard` [tenant_admin,rh], `/admin/tenants(/:tenantId)` [super_admin], `/admin/plans` [super_admin], `/admin/psychometrics(/:testId)` [super_admin], `/admin/ai-usage` [super_admin] (placeholder, sin endpoint backend), `/users` [super_admin,tenant_admin], `/vacancies(/new|/:id|/:id/edit)` [tenant_admin,rh], `/workflows(/:id)` [tenant_admin], `/candidates(/:id)` [tenant_admin,rh], `/psychometrics(/:testId)` [tenant_admin], `/my-interviews` [interviewer], `/messaging` [tenant_admin], `/rules(/:ruleId)` [tenant_admin], `/reports` [tenant_admin,rh], `/audit` [tenant_admin].
Portal (sin Keycloak): `/portal/:token`, `/portal/test`, `/portal/exam`, `/portal/expired`.

## Progreso por fases

- [x] F0 — Login/logout Keycloak básico (previo)
- [x] F1 — Refactor auth completo:
  - `src/auth/authEvents.ts` (pub/sub `session-expired`)
  - `src/auth/keycloak.ts` reescrito: `onTokenExpired`/`getFreshToken` emiten `session-expired` en vez de forzar `keycloak.login()` a ciegas
  - `src/auth/roles.ts` (`AppRole`, `primaryRole`, `ROLE_LABELS`)
  - `src/auth/AuthContext.tsx`: agrega `useCurrentUser()`, re-parsea en `onAuthRefreshSuccess`
  - `src/auth/RequireRole.tsx` (antes `ProtectedRoute`, renombrado) + `src/auth/Can.tsx` (nuevo)
  - `src/api/client.ts`: interceptor de respuesta 401 → `session-expired`; `apiErrorMessage()` helper
  - `src/api/portalClient.ts` (nuevo): axios separado para portal, sesión en `sessionStorage`
  - `src/api/schema.d.ts` generado con `npm run gen:api` (openapi-typescript); `src/api/types.ts` con los re-exports usados
  - `src/main.tsx`: split por `location.pathname.startsWith('/portal')` — portal NO monta Keycloak
- [x] F2 — Shared UI en `src/shared/components/`: `Button`, `Badge`, `Table`+`Column`, `Pagination`, `Modal`+`ConfirmDialog`, `FormField.tsx` (`TextField`/`SelectField`/`TextAreaField`), `PageHeader`, `EmptyState`, `Skeleton`/`TableSkeleton`/`CardsSkeleton`, `Toast`/`ToastProvider`/`useToast`, `ComingSoonPage`. Layout en `src/shared/layouts/`: `AppShell` (sidebar responsive, drawer en móvil/tablet), `nav.ts` (`NAV_ITEMS` config-driven), `SessionExpiredOverlay`. `src/shared/utils/labels.ts` (labels ES-MX, `formatDate`, `formatMoney`, orden de `CandidateState`)
- [x] F3 — Dashboard (`src/features/dashboard/`): `useOverview/useFunnel/useStageTimes`, `StatCard`, `FunnelChart`/`StageTimesChart` (Recharts, paleta validada con skill dataviz — indigo `#4f46e5`, barras horizontales, sin filtro de fecha por hueco #1). Filtro por vacante sí disponible (usa `useVacancies`)
- [x] F4 — Vacantes (`src/features/vacancies/`): listado con filtros (estado server-side, modalidad+búsqueda client-side sobre la página actual), paginación, detalle con cerrar vacante (`ConfirmDialog`), `VacancyForm` (RHF+Zod espejo de `VacancyCreate`, incluye validación salario_max≥salario_min), crear/editar. Reclutador asignado usa `GET /users` filtrado a `role=rh` (no hay endpoint dedicado)
- [x] F5 — Candidatos (`src/features/candidates/`): listado con filtro vacante+estado y alta manual (`CandidateCreateModal`, espejo de `CandidateCreate`). Expediente (`CandidateDetailPage`) con 7 tabs (switch local, sin sub-rutas):
  - **Timeline**: instancia de workflow (`InstanceDetailRead`) con avanzar/omitir paso activo, cambio manual de estado (`TransitionRequest`), historial (`StateHistoryRead`) y notas internas (`NoteRead`/`NoteCreate`)
  - **Evaluaciones**: pruebas psicométricas (asignar de `usePsychometricTests` biblioteca tenant, cancelar) + exámenes técnicos (asignar de exámenes `ready` de la vacante, cancelar)
  - **Entrevistas**: agendar (entrevistador de `GET /users?role=interviewer`, tipo, fecha/hora, duración, ubicación/URL) + listado con estado
  - **Documentos**: subir (multipart, tipo de doc), listar, descargar (URL firmada), eliminar
  - **Mensajes**: envío ad-hoc (canal+asunto+body, sin picker de plantillas — ver hueco) + historial
  - **IA**: `ai_match_score` + botón "Analizar CV" (`POST .../ai-analysis`, 202 encolado)
  - **Proctoring**: sesiones del candidato → detalle con eventos, severidad, integridad en vivo, link a evidencia
  - Hooks en `hooks/useCandidate*.ts` (uno por sub-recurso, todos por candidateId). Labels compartidos (`BLOCK_TYPE_LABELS`, `WORKFLOW_STEP_STATUS_LABELS`, etc.) viven en `shared/utils/labels.ts` porque los usan tanto Timeline (candidates) como el editor (workflows)
- [x] F6 — Workflows (`src/features/workflows/`): listado con filtro por estado + alta (`TemplateCreateModal`, nombre+descripción). Editor (`WorkflowEditorPage`) con reordenar bloques (botones ↑↓, sin drag&drop para no sumar dependencia nueva), agregar/editar/eliminar bloque (`BlockFormModal`, config como JSON crudo — ver hueco), "Guardar cambios" hace `PUT .../blocks` (reemplazo completo, refleja el diseño del backend). Acciones por estado: draft→Publicar/Eliminar borrador, published→Archivar, published\|archived→Nueva versión (crea copia draft y navega a ella). Edición de bloques solo habilitada en draft (el backend restringe `PUT blocks` a plantillas draft)
- [x] F7 — Biblioteca psicométrica (`src/features/psychometrics/`): un solo módulo parametrizado por `scope: 'tenant' | 'global'` sirve tanto `/psychometrics` (tenant_admin, `/api/v1/psychometric-tests`) como `/admin/psychometrics` (super_admin, `/api/v1/admin/psychometric-tests`) — mismos schemas (`TestRead/TestCreate/TestUpdate/TestDetailRead`), distinta base URL. Listado + `TestEditorPage` (crear/editar en una sola página, `testId==='new'` decide el modo) + `TestForm` (RHF+Zod) con constructor de preguntas (`useFieldArray` anidado: preguntas → opciones) y toggle activar/desactivar. Ver hueco sobre la forma propia de `PsychometricQuestion`
- [x] F8 — Exámenes técnicos + panel IA + supervisión proctoring: sin nav item propio, se integró donde corresponde:
  - `VacancyDetailPage` gana `VacancyExamsSection`: generar examen (`question_count`+`time_limit_minutes`), listado con polling automático (`refetchInterval` cada 4s mientras haya alguno `generating`), ver detalle completo con respuestas (`ExamDetailModal`, JSON crudo — ver hueco) y archivar
  - `EvaluationsTab` (candidatos, F5) gana: botón para subir escaneo de examen manuscrito (`upload_exam_scan`, resultados `pending`/`submitted`) y botón para ver `grading_detail` de la calificación IA (`GradingDetailModal`, JSON crudo)
  - Supervisión de proctoring = el tab Proctoring ya construido en F5 (sesiones + eventos + evidencia por candidato); no existe endpoint de monitoreo global en vivo, así que no se agregó una vista aparte
- [x] F9 — Entrevistas + Mensajería:
  - `src/features/interviews/`: `/my-interviews` (interviewer) lista `GET /interviews/mine`, resuelve candidato/vacante por fila con `useCandidate`/`useVacancy` (N+1 aceptado, listas cortas). Acciones: cancelar, marcar no-show (solo si `status==='scheduled'`), `EvaluationModal` (criterios dinámicos `{categoria:puntaje}` → `EvaluationCreate.scores`, recomendación, fortalezas/áreas de oportunidad/comentarios) y lista de evaluaciones ya capturadas por entrevista
  - `src/features/messaging/`: `/messaging` (tenant_admin) CRUD de `MessageTemplateRead/Create/Update` (código+nombre+canal+asunto+cuerpo), activar/desactivar. Sin editor de placeholders asistido (solo texto libre con `$variables`)
- [x] F10 — Reglas + Reportes + Ranking + Audit:
  - `src/features/rules/`: constructor real (no JSON crudo, a diferencia de bloques de workflow) porque `RuleCreate.condition/action` sí están tipados en el Swagger (`ConditionLeaf`, `ConditionGroup`, unión discriminada de acciones). Lista de condiciones (campo+operador+valor) combinadas con AND, selector de acción (`transition_state`/`advance_workflow`/`send_message`) con sub-campos condicionales. Historial de ejecuciones (`ExecutionLogRead`) en el editor. Ver huecos sobre condiciones compuestas y `event_type: schedule`
  - `src/features/reports/`: reutiliza `useOverview/useFunnel/useStageTimes` de `features/dashboard/hooks` (mismo filtro por vacante) + sección nueva de ranking: pesos (`RankingWeights` get/put, tenant-wide) y ranking por vacante seleccionada (`RankingEntry[]` con `components` desglosados, botón "Generar snapshot" que dispara `POST .../ranking/snapshot`, incluye `ai_explanation` server-side aunque la UI aún no la muestra explícitamente). Export CSV client-side en embudo, tiempos por etapa y ranking (`downloadCsv`)
  - `src/features/audit/`: `/audit` tabla paginada de `AuditLogRead` (fecha, actor, método, ruta, status, IP), sin filtros (el endpoint no los expone)
- [x] F11 — Portal candidato completo:
  - `src/features/candidate-portal/hooks/`: `usePsychometricPortal`, `useTechnicalExamPortal` (get view + submit answers, vía `portalApi`), `useProctoring` (arranca sesión y reporta eventos del navegador — ver hueco de alcance)
  - `components/QuestionRenderer.tsx`: renderer genérico compartido por psicométrico y examen técnico (ver hueco sobre forma de `questions`) — radio buttons si hay `options`, textarea de texto libre si no
  - `components/Countdown.tsx`: cuenta regresiva desde `time_limit_minutes`, auto-envía las respuestas actuales al llegar a cero
  - `pages/PsychometricTestPage.tsx` (`/portal/test`): instrucciones, preguntas, countdown, envío, pantalla de agradecimiento; si el resultado ya no está `pending` (completado/cancelado) muestra el mismo mensaje sin repetir el formulario
  - `pages/TechnicalExamPage.tsx` (`/portal/exam`): pantalla previa con botón "Comenzar examen" (pide pantalla completa), luego arranca `useProctoring(true)` y el flujo de preguntas/countdown/envío igual que el psicométrico
  - `ExchangePage`/`PortalExpiredPage` sin cambios (ya eran funcionales)
- [x] F12 — Admin plataforma (empresas, planes, usuarios):
  - `src/features/users/` (`/users`, tenant_admin+super_admin): `useUsers` (paginado, filtro de rol client-side sobre la página actual — ver hueco de `GET /users` sin filtros), alta (`UserFormModal`, rol limitado a `rh|interviewer` por `UserCreate`), edición (`EditUserModal`, solo `full_name`/`phone` — `permissions` JSON no se expone), restablecer contraseña (`ResetPasswordModal` → `POST .../reset-password`), desactivar (`DELETE` es soft-delete, `ConfirmDialog`) y reactivar (`PATCH status:'active'`, botón inline)
  - `src/features/plans/` (`/admin/plans`, super_admin): CRUD de `PlanRead/Create/Update` (nombre, descripción, precio mensual, `limits` como JSON crudo — ver hueco, igual que config de bloques de workflow), activar/desactivar inline (mismo patrón que plantillas de mensajería)
  - `src/features/tenants/` (`/admin/tenants(/:tenantId)`, super_admin): listado con plan resuelto vía `usePlans`, alta (`TenantFormModal`, `plan_id` por select, `settings` como JSON crudo) que navega al detalle recién creado; detalle con edición completa (incluye cambio de `TenantStatus`) y botón "Crear administrador" (`TenantAdminFormModal` → `POST .../admins`) — sin listado de administradores existentes por falta de endpoint (ver hueco)
  - `/admin/ai-usage` queda como `ComingSoonPage` en `PLACEHOLDER_ROUTES`: el Swagger no expone ningún método bajo esa ruta, no hay nada que integrar

Con F12 no quedan fases pendientes del plan original; el trabajo restante es deuda técnica ya documentada en los huecos (JSON crudo en vez de formularios tipados, exportaciones client-side, endpoints de solo-lectura faltantes) y la verificación en navegador contra el backend real.

## Notas para retomar

- Backend corre con docker-compose; API en `VITE_API_URL`, Keycloak en `VITE_KEYCLOAK_URL` (ver `frontend/.env`).
- Swagger fuente de verdad: `documentacion backend.txt` (raíz del repo, JSON minificado). Regenerar tipos: `npm run gen:api`.
- Convención: texto UI en español (MX), código en inglés. Comentarios estilo existente (español, breves).
- **Gotcha docker**: `docker-compose.override.yml` monta `./frontend:/app` pero `node_modules` es volumen anónimo (no sincroniza con el host). Tras `npm install` en el host, correr también `docker compose exec frontend npm install` para que el contenedor vea los paquetes nuevos.
- Deps nuevas instaladas esta sesión previa: `react-hook-form`, `zod`, `@hookform/resolvers` (v5, compatible con zod v4), `recharts` (+ peer `react-is`), `lucide-react`, `openapi-typescript` (dev). F5-F12 no agregaron dependencias nuevas.
- `npm run build` (tsc+vite) y `npm run lint` verdes al cierre de esta sesión (F1-F12). No se pudo levantar `docker compose` en esta sesión (Docker Desktop no estaba corriendo) — F12 no se probó contra el backend real ni en navegador.
- **Pendiente de verificar en navegador** (nada de esto se probó contra el backend real ni en un browser real):
  - Todo lo ya pendiente de F1-F8 (login end-to-end, expediente de candidato, asignación de pruebas/exámenes, editor de workflows, documentos/proctoring, constructor de preguntas psicométricas, generación de examen con IA, escaneo+OCR)
  - F9: `/interviews/mine` trae datos reales para un usuario `interviewer`; cancelar/no-show respetan las transiciones que el backend permite; `EvaluationCreate.scores` con claves libres es aceptado; plantillas de mensajería CRUD contra `/message-templates`
  - F10: constructor de reglas guarda condiciones/acciones que el backend evalúa correctamente al cambiar de estado un candidato; pesos de ranking persisten en `tenant.settings`; generar snapshot no falla si la vacante no tiene candidatos evaluados; audit-log cae bien con datos reales (paginación)
  - F11 — el más crítico de verificar en vivo: (1) `/portal/test` y `/portal/exam` renderizan las preguntas reales devueltas por el backend (la forma exacta de `questions` es una suposición nuestra, ver hueco), (2) countdown auto-envía sin perder respuestas, (3) `useProctoring` no rompe el flujo del examen si `/proctoring/start` falla, (4) pantalla completa + eventos de proctoring se reportan sin banear al candidato por falsos positivos, (5) sesión de portal (`sessionStorage`) sobrevive un refresh de página a medio examen
  - F12: (1) `GET /users` con un token `super_admin` real — confirmar si devuelve vacío o error (afecta si `/users` es usable para ese rol, ver hueco), (2) alta de usuario/tenant/plan contra el backend real (`temporary_password` cumple la política de Keycloak/backend), (3) `PATCH /admin/tenants/{id}` con `status` distinto realmente bloquea/reactiva el tenant, (4) `POST /admin/tenants/{id}/admins` crea el usuario en el tenant correcto y no en el del actor
- Warning de bundle: build reporta chunk de ~975KB (sin code-splitting todavía, creció con F5-F12). No urgente en fase actual; considerar `React.lazy` por feature cuando crezcan más módulos.
