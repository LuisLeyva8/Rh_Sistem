"""Seed de desarrollo: plan Starter, tenant demo, perfiles de negocio para los
usuarios de prueba importados en Keycloak (tenantadmin, rh1) y un pipeline de
datos de demostración (15 vacantes, 20 candidatos, 4 workflows con distinto
nivel de automatización y 5 reglas de negocio en al menos 4 áreas).

Ejecutar: python -m app.db.seed  (requiere Postgres y Keycloak arriba)
"""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.keycloak_admin import get_keycloak_admin
from app.core.logging import configure_logging
from app.core.security.keycloak import Role
from app.db.session import dispose_engine, get_sessionmaker
from app.modules.candidates.models import (
    Candidate,
    CandidateState,
    CandidateStateHistory,
    StateTrigger,
)
from app.modules.exams.models import (
    ExamResult,
    ExamResultStatus,
    ExamSource,
    ExamStatus,
    TechnicalExam,
)
from app.modules.interviews.models import (
    Interview,
    InterviewEvaluation,
    InterviewKind,
    InterviewStatus,
    MeetingProvider,
    Recommendation,
)
from app.modules.messaging.models import MessageTemplate
from app.modules.psychometrics.models import PsychometricResult, PsychometricTest, ResultStatus
from app.modules.rules.models import Rule, RuleEventType
from app.modules.tenants.models import SubscriptionPlan, Tenant
from app.modules.users.models import AppUser
from app.modules.vacancies.models import (
    ContractType,
    RecruitmentSource,
    Seniority,
    Vacancy,
    VacancyStatus,
    WorkMode,
)
from app.modules.workflows.blocks import MessageChannel, validate_block_config
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.models import (
    BlockType,
    ExecutionMode,
    WorkflowInstanceStatus,
    WorkflowTemplate,
    WorkflowTemplateBlock,
    WorkflowTemplateStatus,
)

logger = structlog.get_logger(__name__)

DEMO_TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")

DEMO_USERS: list[tuple[str, Role]] = [
    ("tenantadmin", Role.TENANT_ADMIN),
    ("rh1", Role.RH),
]

# Vacante marcador para saber si el pipeline de demo ya corrió (idempotencia
# gruesa: si existe, todo el bloque de vacantes/candidatos/workflows/reglas
# se omite completo en vez de checar entidad por entidad).
_PIPELINE_MARKER_TITLE = "Desarrollador Backend Python (Senior)"


# --------------------------------------------------------------------------- #
# Catálogo de vacantes (15, repartidas en 7 áreas y 4 flujos de workflow)
# --------------------------------------------------------------------------- #

VACANCY_DEFS: list[dict[str, Any]] = [
    {
        "key": "tec_backend",
        "flow": "auto_total",
        "title": "Desarrollador Backend Python (Senior)",
        "area": "Tecnología",
        "department": "Ingeniería",
        "description": (
            "Diseña y mantiene los servicios core de la plataforma: APIs REST de alto "
            "rendimiento, integraciones y arquitectura orientada a eventos."
        ),
        "requirements": (
            "5+ años con Python, FastAPI o Django, PostgreSQL, Docker y pruebas automatizadas."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.REMOTE,
        "seniority": Seniority.SENIOR,
        "competencies": ["Resolución de problemas", "Trabajo en equipo", "Comunicación"],
        "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "salary_min": "35000",
        "salary_max": "55000",
    },
    {
        "key": "tec_frontend",
        "flow": "auto_total",
        "title": "Desarrollador Frontend React",
        "area": "Tecnología",
        "department": "Ingeniería",
        "description": (
            "Construye la interfaz del portal de candidatos y el panel de RH con foco en "
            "accesibilidad, rendimiento y consistencia visual."
        ),
        "requirements": (
            "3+ años con React, TypeScript y consumo de APIs REST; deseable Tailwind CSS."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.HYBRID,
        "seniority": Seniority.MID,
        "competencies": ["Atención al detalle", "Trabajo en equipo", "Creatividad"],
        "technologies": ["React", "TypeScript", "Tailwind CSS"],
        "salary_min": "28000",
        "salary_max": "40000",
    },
    {
        "key": "tec_devops",
        "flow": "auto_total",
        "title": "DevOps Engineer",
        "area": "Tecnología",
        "department": "Ingeniería",
        "description": (
            "Administra la infraestructura cloud y los pipelines de CI/CD, garantizando "
            "despliegues confiables y observabilidad del sistema."
        ),
        "requirements": (
            "Experiencia con Kubernetes, Terraform, AWS y pipelines de integración continua."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.REMOTE,
        "seniority": Seniority.SENIOR,
        "competencies": ["Resolución de problemas", "Autonomía", "Comunicación"],
        "technologies": ["Kubernetes", "Terraform", "AWS", "CI/CD"],
        "salary_min": "40000",
        "salary_max": "60000",
    },
    {
        "key": "mkt_digital",
        "flow": "auto_total",
        "title": "Especialista en Marketing Digital",
        "area": "Marketing",
        "department": "Mercadotecnia",
        "description": (
            "Planea y ejecuta campañas de adquisición en buscadores y redes sociales, "
            "midiendo su retorno con herramientas de analítica."
        ),
        "requirements": "2+ años con Google Ads, Meta Ads, SEO y analítica web.",
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.HYBRID,
        "seniority": Seniority.MID,
        "competencies": ["Creatividad", "Orientación a resultados", "Comunicación"],
        "technologies": ["Google Ads", "Meta Ads", "SEO", "Analytics"],
        "salary_min": "18000",
        "salary_max": "26000",
    },
    {
        "key": "ventas_ejecutivo",
        "flow": "presencial",
        "title": "Ejecutivo de Ventas",
        "area": "Ventas",
        "department": "Comercial",
        "description": (
            "Prospecta y cierra ventas de nuevos clientes en la zona metropolitana, con "
            "esquema de comisiones."
        ),
        "requirements": (
            "1+ año en ventas de campo o telefónicas; disponibilidad para viajar dentro de "
            "la ciudad."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.JUNIOR,
        "competencies": ["Negociación", "Orientación a resultados", "Comunicación"],
        "technologies": ["CRM", "Excel"],
        "salary_min": "12000",
        "salary_max": "18000",
    },
    {
        "key": "ventas_keyaccount",
        "flow": "presencial",
        "title": "Gerente de Cuenta Key Account",
        "area": "Ventas",
        "department": "Comercial",
        "description": (
            "Administra la relación comercial con los clientes estratégicos de la compañía "
            "y su crecimiento anual."
        ),
        "requirements": "4+ años gestionando cuentas clave B2B; inglés intermedio.",
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.HYBRID,
        "seniority": Seniority.SENIOR,
        "competencies": ["Negociación", "Pensamiento estratégico", "Liderazgo"],
        "technologies": ["CRM", "Power BI"],
        "salary_min": "30000",
        "salary_max": "45000",
    },
    {
        "key": "ventas_sdr",
        "flow": "presencial",
        "title": "Representante de Desarrollo de Negocio (SDR)",
        "area": "Ventas",
        "department": "Comercial",
        "description": (
            "Genera y califica prospectos para el equipo de ventas mediante llamadas, "
            "correo y redes sociales."
        ),
        "requirements": "Experiencia previa en prospección o call center; buena redacción.",
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.JUNIOR,
        "competencies": ["Resiliencia", "Comunicación", "Orientación a resultados"],
        "technologies": ["CRM", "LinkedIn Sales Navigator"],
        "salary_min": "11000",
        "salary_max": "15000",
    },
    {
        "key": "atc_agente",
        "flow": "presencial",
        "title": "Agente de Servicio al Cliente",
        "area": "Atención a Cliente",
        "department": "Customer Success",
        "description": (
            "Atiende solicitudes y quejas de clientes por teléfono y chat, cuidando "
            "tiempos de respuesta y satisfacción."
        ),
        "requirements": "Experiencia en atención a cliente; buena dicción y manejo de estrés.",
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.JUNIOR,
        "competencies": ["Empatía", "Paciencia", "Comunicación"],
        "technologies": ["Zendesk", "CRM"],
        "salary_min": "9000",
        "salary_max": "12000",
    },
    {
        "key": "atc_success",
        "flow": "presencial",
        "title": "Especialista en Customer Success",
        "area": "Atención a Cliente",
        "department": "Customer Success",
        "description": (
            "Acompaña a los clientes después de la venta para asegurar adopción, "
            "renovación y expansión de cuentas."
        ),
        "requirements": (
            "2+ años en customer success o soporte B2B; orientación a métricas de retención."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.HYBRID,
        "seniority": Seniority.MID,
        "competencies": ["Empatía", "Orientación a resultados", "Comunicación"],
        "technologies": ["Zendesk", "CRM", "Power BI"],
        "salary_min": "16000",
        "salary_max": "22000",
    },
    {
        "key": "rh_reclutador",
        "flow": "mixto",
        "title": "Reclutador de Talento",
        "area": "Recursos Humanos",
        "department": "RH",
        "description": (
            "Gestiona el ciclo completo de reclutamiento para vacantes operativas y "
            "administrativas."
        ),
        "requirements": (
            "2+ años en reclutamiento masivo o especializado; manejo de entrevistas por "
            "competencias."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.HYBRID,
        "seniority": Seniority.MID,
        "competencies": ["Comunicación", "Organización", "Empatía"],
        "technologies": ["ATS", "LinkedIn Recruiter"],
        "salary_min": "15000",
        "salary_max": "20000",
    },
    {
        "key": "rh_generalista",
        "flow": "mixto",
        "title": "Generalista de RH",
        "area": "Recursos Humanos",
        "department": "RH",
        "description": (
            "Da soporte a nómina, altas/bajas, clima laboral y cumplimiento normativo del "
            "área de RH."
        ),
        "requirements": (
            "3+ años en RH generalista; conocimiento de la Ley Federal del Trabajo."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.MID,
        "competencies": ["Organización", "Discreción", "Comunicación"],
        "technologies": ["Excel", "Sistemas de nómina"],
        "salary_min": "16000",
        "salary_max": "22000",
    },
    {
        "key": "fin_contable",
        "flow": "mixto",
        "title": "Analista Contable",
        "area": "Finanzas",
        "department": "Contabilidad",
        "description": (
            "Responsable de la contabilización de operaciones, conciliaciones bancarias y "
            "apoyo en cierres mensuales."
        ),
        "requirements": "2+ años en contabilidad; manejo de CFDI y conciliaciones bancarias.",
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.MID,
        "competencies": ["Atención al detalle", "Organización", "Ética"],
        "technologies": ["Excel", "CONTPAQi"],
        "salary_min": "14000",
        "salary_max": "19000",
    },
    {
        "key": "fin_financiero",
        "flow": "mixto",
        "title": "Analista Financiero",
        "area": "Finanzas",
        "department": "Finanzas",
        "description": (
            "Elabora reportes financieros, flujos de efectivo y análisis de rentabilidad "
            "para la dirección."
        ),
        "requirements": "2+ años en análisis financiero; Excel avanzado y modelado financiero.",
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.HYBRID,
        "seniority": Seniority.MID,
        "competencies": ["Pensamiento analítico", "Atención al detalle", "Comunicación"],
        "technologies": ["Excel", "Power BI"],
        "salary_min": "18000",
        "salary_max": "25000",
    },
    {
        "key": "ops_logistica",
        "flow": "manual",
        "title": "Coordinador de Logística",
        "area": "Operaciones",
        "department": "Logística",
        "description": (
            "Coordina rutas de distribución, inventarios y proveedores de transporte para "
            "asegurar entregas a tiempo."
        ),
        "requirements": (
            "2+ años coordinando logística o cadena de suministro; licencia de manejo vigente."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.MID,
        "competencies": ["Organización", "Resolución de problemas", "Liderazgo"],
        "technologies": ["Excel", "WMS"],
        "salary_min": "15000",
        "salary_max": "20000",
    },
    {
        "key": "ops_almacen",
        "flow": "manual",
        "title": "Supervisor de Almacén",
        "area": "Operaciones",
        "department": "Logística",
        "description": (
            "Supervisa al equipo de almacén, controla inventarios físicos y garantiza el "
            "cumplimiento de seguridad."
        ),
        "requirements": (
            "1+ año supervisando personal de almacén; disponibilidad de horario rotativo."
        ),
        "contract_type": ContractType.PERMANENT,
        "work_mode": WorkMode.ONSITE,
        "seniority": Seniority.JUNIOR,
        "competencies": ["Liderazgo", "Organización", "Atención al detalle"],
        "technologies": ["Excel", "WMS"],
        "salary_min": "11000",
        "salary_max": "15000",
    },
]

VACANCY_FLOW: dict[str, str] = {entry["key"]: entry["flow"] for entry in VACANCY_DEFS}

_BlockDef = tuple[BlockType, ExecutionMode, str, dict[str, Any]]


# --------------------------------------------------------------------------- #
# Candidatos (20, repartidos entre las 15 vacantes)
# --------------------------------------------------------------------------- #

CANDIDATE_DEFS: list[dict[str, Any]] = [
    {
        "vacancy_key": "tec_backend",
        "full_name": "Diego Hernández Ruiz",
        "email": "diego.hernandez1@example.com",
        "phone": "+52 55 1010 2001",
        "whatsapp": "+52 55 1010 2001",
        "source": RecruitmentSource.LINKEDIN,
        "outcome": "auto_complete",
        "ai_match_score": "88",
        "exam_score": "100",
    },
    {
        "vacancy_key": "tec_backend",
        "full_name": "Fernanda López Castro",
        "email": "fernanda.lopez2@example.com",
        "phone": "+52 55 1010 2002",
        "whatsapp": None,
        "source": RecruitmentSource.INDEED,
        "outcome": "auto_gate_paused",
        "ai_match_score": "45",
        "exam_score": None,
    },
    {
        "vacancy_key": "tec_frontend",
        "full_name": "Ricardo Torres Medina",
        "email": "ricardo.torres3@example.com",
        "phone": "+52 55 1010 2003",
        "whatsapp": "+52 55 1010 2003",
        "source": RecruitmentSource.OCC,
        "outcome": "auto_complete",
        "ai_match_score": "91",
        "exam_score": "80",
    },
    {
        "vacancy_key": "tec_frontend",
        "full_name": "Paulina Gómez Sánchez",
        "email": "paulina.gomez4@example.com",
        "phone": "+52 55 1010 2004",
        "whatsapp": None,
        "source": RecruitmentSource.COMPUTRABAJO,
        "outcome": "auto_complete",
        "ai_match_score": "82",
        "exam_score": "100",
    },
    {
        "vacancy_key": "tec_devops",
        "full_name": "Emilio Vargas Ortiz",
        "email": "emilio.vargas5@example.com",
        "phone": "+52 55 1010 2005",
        "whatsapp": "+52 55 1010 2005",
        "source": RecruitmentSource.LINKEDIN,
        "outcome": "auto_complete",
        "ai_match_score": "68",
        "exam_score": "80",
    },
    {
        "vacancy_key": "mkt_digital",
        "full_name": "Renata Cabrera Luna",
        "email": "renata.cabrera6@example.com",
        "phone": "+52 55 1010 2006",
        "whatsapp": None,
        "source": RecruitmentSource.FACEBOOK,
        "outcome": "auto_complete",
        "ai_match_score": "73",
        "exam_score": None,
    },
    {
        "vacancy_key": "ventas_ejecutivo",
        "full_name": "Jorge Alberto Ramírez",
        "email": "jorge.ramirez7@example.com",
        "phone": "+52 55 1010 2007",
        "whatsapp": "+52 55 1010 2007",
        "source": RecruitmentSource.OCC,
        "outcome": "presencial_waiting",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "ventas_ejecutivo",
        "full_name": "Karla Ibáñez Solís",
        "email": "karla.ibanez8@example.com",
        "phone": "+52 55 1010 2008",
        "whatsapp": None,
        "source": RecruitmentSource.INTERNAL,
        "outcome": "presencial_hired",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "ventas_keyaccount",
        "full_name": "Sergio Padilla Nuñez",
        "email": "sergio.padilla9@example.com",
        "phone": "+52 55 1010 2009",
        "whatsapp": "+52 55 1010 2009",
        "source": RecruitmentSource.LINKEDIN,
        "outcome": "presencial_waiting",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "ventas_keyaccount",
        "full_name": "Melissa Aguirre Peña",
        "email": "melissa.aguirre10@example.com",
        "phone": "+52 55 1010 2010",
        "whatsapp": None,
        "source": RecruitmentSource.COMPUTRABAJO,
        "outcome": "presencial_rejected",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "ventas_sdr",
        "full_name": "Iván Domínguez Rojas",
        "email": "ivan.dominguez11@example.com",
        "phone": "+52 55 1010 2011",
        "whatsapp": "+52 55 1010 2011",
        "source": RecruitmentSource.INDEED,
        "outcome": "presencial_waiting",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "atc_agente",
        "full_name": "Ximena Cortés Bravo",
        "email": "ximena.cortes12@example.com",
        "phone": "+52 55 1010 2012",
        "whatsapp": None,
        "source": RecruitmentSource.OCC,
        "outcome": "presencial_waiting",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "atc_agente",
        "full_name": "Adrián Guerrero Fuentes",
        "email": "adrian.guerrero13@example.com",
        "phone": "+52 55 1010 2013",
        "whatsapp": "+52 55 1010 2013",
        "source": RecruitmentSource.FACEBOOK,
        "outcome": "presencial_waiting",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "atc_success",
        "full_name": "Natalia Reyes Campos",
        "email": "natalia.reyes14@example.com",
        "phone": "+52 55 1010 2014",
        "whatsapp": None,
        "source": RecruitmentSource.LINKEDIN,
        "outcome": "presencial_hired",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "rh_reclutador",
        "full_name": "Mauricio Salinas Vega",
        "email": "mauricio.salinas15@example.com",
        "phone": "+52 55 1010 2015",
        "whatsapp": None,
        "source": RecruitmentSource.INTERNAL,
        "outcome": "mixto_waiting_cv",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "rh_reclutador",
        "full_name": "Daniela Cervantes Ríos",
        "email": "daniela.cervantes16@example.com",
        "phone": "+52 55 1010 2016",
        "whatsapp": "+52 55 1010 2016",
        "source": RecruitmentSource.OCC,
        "outcome": "mixto_cv_approved_continues",
        "ai_match_score": "79",
        "exam_score": None,
    },
    {
        "vacancy_key": "rh_generalista",
        "full_name": "Héctor Villareal Soto",
        "email": "hector.villareal17@example.com",
        "phone": "+52 55 1010 2017",
        "whatsapp": None,
        "source": RecruitmentSource.COMPUTRABAJO,
        "outcome": "mixto_waiting_cv",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "fin_contable",
        "full_name": "Alejandra Montes Rubio",
        "email": "alejandra.montes18@example.com",
        "phone": "+52 55 1010 2018",
        "whatsapp": None,
        "source": RecruitmentSource.INDEED,
        "outcome": "mixto_waiting_cv",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "fin_financiero",
        "full_name": "Gustavo Farías Delgado",
        "email": "gustavo.farias19@example.com",
        "phone": "+52 55 1010 2019",
        "whatsapp": "+52 55 1010 2019",
        "source": RecruitmentSource.LINKEDIN,
        "outcome": "mixto_waiting_cv",
        "ai_match_score": None,
        "exam_score": None,
    },
    {
        "vacancy_key": "ops_logistica",
        "full_name": "Brenda Zamora Aceves",
        "email": "brenda.zamora20@example.com",
        "phone": "+52 55 1010 2020",
        "whatsapp": None,
        "source": RecruitmentSource.OCC,
        "outcome": "manual_waiting_cv",
        "ai_match_score": None,
        "exam_score": None,
    },
]


# --------------------------------------------------------------------------- #
# Reglas de negocio (al menos 4 áreas + 1 regla global)
# --------------------------------------------------------------------------- #

RULE_DEFS: list[dict[str, Any]] = [
    {
        "vacancy_key": "tec_backend",
        "name": "Auto-avance por match de IA alto",
        "description": (
            "Si una transición manual deja al candidato con match de IA >= 85, se avanza "
            "el workflow automáticamente sin esperar revisión adicional."
        ),
        "event_type": RuleEventType.STATE_CHANGED,
        "condition": {"field": "ai_match_score", "op": "gte", "value": 85},
        "action": {"type": "advance_workflow"},
    },
    {
        "vacancy_key": "ventas_ejecutivo",
        "name": "Recordatorio de entrevista pendiente de agendar",
        "description": (
            "Notifica al candidato si lleva 3+ días esperando que RH agende su "
            "entrevista presencial."
        ),
        "event_type": RuleEventType.SCHEDULE,
        "condition": {
            "all": [
                {"field": "state", "op": "eq", "value": CandidateState.HR_INTERVIEW.value},
                {"field": "days_in_state", "op": "gte", "value": 3},
            ]
        },
        "action": {
            "type": "send_message",
            "channel": "email",
            "template_code": "recordatorio_entrevista_pendiente",
        },
    },
    {
        "vacancy_key": "rh_reclutador",
        "name": "Auto-descarte por inactividad en revisión de CV",
        "description": (
            "Rechaza automáticamente candidatos cuyo CV lleva 5+ días sin revisión "
            "manual por RH."
        ),
        "event_type": RuleEventType.SCHEDULE,
        "condition": {
            "all": [
                {"field": "state", "op": "eq", "value": CandidateState.NEW.value},
                {"field": "days_in_state", "op": "gte", "value": 5},
            ]
        },
        "action": {"type": "transition_state", "to_state": CandidateState.REJECTED.value},
    },
    {
        "vacancy_key": "ops_logistica",
        "name": "Seguimiento de revisión de CV",
        "description": (
            "Envía un correo de seguimiento al candidato si su CV lleva 7+ días "
            "esperando revisión manual."
        ),
        "event_type": RuleEventType.SCHEDULE,
        "condition": {
            "all": [
                {"field": "state", "op": "eq", "value": CandidateState.NEW.value},
                {"field": "days_in_state", "op": "gte", "value": 7},
            ]
        },
        "action": {
            "type": "send_message",
            "channel": "email",
            "template_code": "recordatorio_revision_cv",
        },
    },
    {
        "vacancy_key": None,  # regla global: aplica a todas las vacantes del tenant
        "name": "Auto-rechazo por examen técnico reprobado",
        "description": (
            "Rechaza automáticamente, en cualquier vacante del tenant, a un candidato cuyo "
            "examen técnico calificado quede por debajo de 50."
        ),
        "event_type": RuleEventType.STATE_CHANGED,
        "condition": {"field": "technical_exam_score", "op": "lt", "value": 50},
        "action": {"type": "transition_state", "to_state": CandidateState.REJECTED.value},
    },
]


# --------------------------------------------------------------------------- #
# Preguntas de la prueba psicométrica y del examen técnico
# --------------------------------------------------------------------------- #

PSYCHOMETRIC_QUESTIONS: list[dict[str, Any]] = [
    {
        "id": 1,
        "text": "¿Cómo prefieres resolver un conflicto en equipo?",
        "options": [
            {"value": "a", "label": "Evito la confrontación", "score": 40},
            {"value": "b", "label": "Busco el diálogo abierto con las partes", "score": 100},
            {"value": "c", "label": "Impongo mi punto de vista", "score": 20},
        ],
    },
    {
        "id": 2,
        "text": "Ante una fecha límite muy ajustada...",
        "options": [
            {
                "value": "a",
                "label": "Me organizo y, de ser necesario, trabajo horas extra",
                "score": 100,
            },
            {"value": "b", "label": "Pido ayuda al equipo para repartir la carga", "score": 90},
            {"value": "c", "label": "Dejo la tarea para después", "score": 10},
        ],
    },
    {
        "id": 3,
        "text": "Mi estilo de comunicación es principalmente...",
        "options": [
            {"value": "a", "label": "Directo y claro", "score": 100},
            {"value": "b", "label": "Indirecto, prefiero insinuar", "score": 50},
            {"value": "c", "label": "Evito comunicar si puedo", "score": 10},
        ],
    },
    {
        "id": 4,
        "text": "Frente a un error propio en el trabajo...",
        "options": [
            {"value": "a", "label": "Lo reconozco y lo corrijo de inmediato", "score": 100},
            {"value": "b", "label": "Busco explicaciones externas", "score": 20},
            {"value": "c", "label": "Prefiero que nadie se entere", "score": 0},
        ],
    },
    {
        "id": 5,
        "text": "Lo que más me motiva de un nuevo empleo es...",
        "options": [
            {"value": "a", "label": "El crecimiento profesional", "score": 90},
            {"value": "b", "label": "La estabilidad laboral", "score": 70},
            {"value": "c", "label": "Únicamente el salario", "score": 50},
        ],
    },
]

TECH_EXAM_QUESTIONS: list[dict[str, Any]] = [
    {
        "id": 1,
        "kind": "multiple_choice",
        "points": 2,
        "grading_mode": "ai",
        "text": (
            "¿Qué estructura de datos ofrece complejidad O(1) en promedio para "
            "inserción y búsqueda?"
        ),
        "options": [
            {"value": "a", "label": "Tabla hash"},
            {"value": "b", "label": "Lista enlazada"},
            {"value": "c", "label": "Arreglo ordenado"},
            {"value": "d", "label": "Árbol binario de búsqueda"},
        ],
        "correct_value": "a",
        "expected_answer": None,
    },
    {
        "id": 2,
        "kind": "multiple_choice",
        "points": 2,
        "grading_mode": "ai",
        "text": "¿Qué comando de Git crea una nueva rama y cambia a ella en un solo paso?",
        "options": [
            {"value": "a", "label": "git checkout -b <rama>"},
            {"value": "b", "label": "git merge <rama>"},
            {"value": "c", "label": "git rebase <rama>"},
            {"value": "d", "label": "git clone <rama>"},
        ],
        "correct_value": "a",
        "expected_answer": None,
    },
    {
        "id": 3,
        "kind": "multiple_choice",
        "points": 2,
        "grading_mode": "ai",
        "text": "¿Qué código de estado HTTP indica que un recurso fue creado exitosamente?",
        "options": [
            {"value": "a", "label": "200"},
            {"value": "b", "label": "201"},
            {"value": "c", "label": "204"},
            {"value": "d", "label": "404"},
        ],
        "correct_value": "b",
        "expected_answer": None,
    },
    {
        "id": 4,
        "kind": "multiple_choice",
        "points": 2,
        "grading_mode": "ai",
        "text": (
            "¿Qué principio SOLID establece que una clase debe tener una sola razón "
            "para cambiar?"
        ),
        "options": [
            {"value": "a", "label": "Principio de responsabilidad única"},
            {"value": "b", "label": "Principio de abierto/cerrado"},
            {"value": "c", "label": "Principio de sustitución de Liskov"},
            {"value": "d", "label": "Principio de inversión de dependencias"},
        ],
        "correct_value": "a",
        "expected_answer": None,
    },
    {
        "id": 5,
        "kind": "multiple_choice",
        "points": 2,
        "grading_mode": "ai",
        "text": "¿Qué herramienta se usa comúnmente para contenerizar aplicaciones?",
        "options": [
            {"value": "a", "label": "Docker"},
            {"value": "b", "label": "Git"},
            {"value": "c", "label": "Jira"},
            {"value": "d", "label": "Figma"},
        ],
        "correct_value": "a",
        "expected_answer": None,
    },
]


async def seed() -> None:
    configure_logging()
    identity = get_keycloak_admin()

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))

        plan = await session.scalar(
            select(SubscriptionPlan).where(SubscriptionPlan.name == "Starter")
        )
        if plan is None:
            plan = SubscriptionPlan(
                name="Starter",
                description="Plan inicial de desarrollo",
                limits={"max_users": 10, "max_vacancies": 20, "ai_tokens_month": 1_000_000},
            )
            session.add(plan)
            await session.flush()
            logger.info("seed_plan_created", plan_id=str(plan.id))

        tenant = await session.get(Tenant, DEMO_TENANT_ID)
        if tenant is None:
            tenant = Tenant(id=DEMO_TENANT_ID, name="Empresa Demo", plan_id=plan.id)
            session.add(tenant)
            await session.flush()
            logger.info("seed_tenant_created", tenant_id=str(DEMO_TENANT_ID))

        for username, role in DEMO_USERS:
            kc_user = await identity.get_user_by_username(username)
            if kc_user is None:
                logger.warning("seed_keycloak_user_missing", username=username)
                continue
            existing = await session.scalar(
                select(AppUser).where(AppUser.keycloak_sub == UUID(kc_user["id"]))
            )
            if existing is not None:
                continue
            full_name = f"{kc_user.get('firstName', '')} {kc_user.get('lastName', '')}".strip()
            session.add(
                AppUser(
                    keycloak_sub=UUID(kc_user["id"]),
                    tenant_id=DEMO_TENANT_ID,
                    email=kc_user["email"],
                    full_name=full_name,
                    role=role,
                )
            )
            logger.info("seed_user_created", username=username, role=role.value)
        await session.flush()

        tenant_admin = await session.scalar(
            select(AppUser)
            .where(AppUser.tenant_id == DEMO_TENANT_ID, AppUser.role == Role.TENANT_ADMIN)
            .order_by(AppUser.created_at)
        )
        rh_user = await session.scalar(
            select(AppUser)
            .where(AppUser.tenant_id == DEMO_TENANT_ID, AppUser.role == Role.RH)
            .order_by(AppUser.created_at)
        )
        if tenant_admin is None or rh_user is None:
            logger.warning("seed_pipeline_skipped_missing_users")
        else:
            marker = await session.scalar(
                select(Vacancy).where(
                    Vacancy.tenant_id == DEMO_TENANT_ID, Vacancy.title == _PIPELINE_MARKER_TITLE
                )
            )
            if marker is not None:
                logger.info("seed_pipeline_already_present")
            else:
                await _seed_demo_pipeline(session, tenant_admin, rh_user)

    await dispose_engine()
    logger.info("seed_done")


async def _seed_demo_pipeline(
    session: AsyncSession, tenant_admin: AppUser, rh_user: AppUser
) -> None:
    """Vacantes + candidatos + workflows + reglas de demostración: 4 flujos
    con distinto nivel de automatización (100% automático con entrevista en
    línea, automático hasta el psicométrico + entrevista presencial manual,
    mixto y 100% manual), repartidos en 7 áreas y con 20 candidatos ya
    postulados en distintas etapas del embudo."""
    message_templates = await _seed_message_templates(session, tenant_admin.id)
    psychometric_test = await _seed_psychometric_test(session, tenant_admin.id)
    templates = await _seed_workflow_templates(session, tenant_admin.id, psychometric_test.id)
    vacancies = await _seed_vacancies(session, rh_user.id, templates)
    technical_exams = await _seed_technical_exams(session, rh_user.id, vacancies)
    await _seed_rules(session, tenant_admin.id, vacancies)
    await _seed_candidates(
        session, rh_user.id, vacancies, templates, psychometric_test, technical_exams
    )
    logger.info(
        "seed_pipeline_created",
        message_templates=len(message_templates),
        workflow_templates=len(templates),
        vacancies=len(vacancies),
        technical_exams=len(technical_exams),
        rules=len(RULE_DEFS),
        candidates=len(CANDIDATE_DEFS),
    )


async def _seed_message_templates(
    session: AsyncSession, actor_id: UUID
) -> list[MessageTemplate]:
    definitions = [
        (
            "invitacion_proceso",
            "Invitación al proceso",
            "¡Gracias por tu interés, $candidate_name!",
            "Hola $candidate_name,\n\nHemos recibido tu postulación a $vacancy_title y tu "
            "perfil pasó la primera revisión. En los próximos días recibirás las "
            "instrucciones para continuar con el proceso (evaluaciones y/o entrevista).\n\n"
            "Saludos,\nEquipo de Talento",
        ),
        (
            "invitacion_entrevista_online",
            "Aviso de entrevista en línea",
            "Tu entrevista en línea está lista",
            "Hola $candidate_name,\n\n¡Buenas noticias! Completaste las evaluaciones para "
            "$vacancy_title. En breve te compartiremos el enlace de la videollamada para "
            "tu entrevista con RH.\n\nSaludos,\nEquipo de Talento",
        ),
        (
            "recordatorio_entrevista_pendiente",
            "Recordatorio de entrevista pendiente",
            "Seguimos coordinando tu entrevista",
            "Hola $candidate_name,\n\nQueremos confirmarte que seguimos coordinando tu "
            "entrevista presencial para $vacancy_title. Te contactaremos muy pronto con "
            "fecha y hora.\n\nSaludos,\nEquipo de Talento",
        ),
        (
            "recordatorio_revision_cv",
            "Recordatorio de revisión de CV",
            "Seguimos revisando tu postulación",
            "Hola $candidate_name,\n\nTu CV para $vacancy_title sigue en revisión por "
            "nuestro equipo. Te "
            "avisaremos en cuanto tengamos una actualización.\n\nSaludos,\nEquipo de Talento",
        ),
    ]
    created = []
    for code, name, subject, body in definitions:
        template = MessageTemplate(
            tenant_id=DEMO_TENANT_ID,
            created_by=actor_id,
            code=code,
            name=name,
            channel=MessageChannel.EMAIL,
            subject=subject,
            body=body,
        )
        session.add(template)
        created.append(template)
    await session.flush()
    logger.info("seed_message_templates_created", count=len(created))
    return created


async def _seed_psychometric_test(session: AsyncSession, actor_id: UUID) -> PsychometricTest:
    test = PsychometricTest(
        tenant_id=DEMO_TENANT_ID,
        created_by=actor_id,
        name="Evaluación de Competencias Generales",
        description="Prueba psicométrica base aplicada en las vacantes con flujo automatizado.",
        instructions=(
            "Responde cada pregunta eligiendo la opción que mejor te describa. No hay "
            "respuestas correctas o incorrectas."
        ),
        time_limit_minutes=20,
        questions=PSYCHOMETRIC_QUESTIONS,
    )
    session.add(test)
    await session.flush()
    logger.info("seed_psychometric_test_created", test_id=str(test.id))
    return test


async def _seed_workflow_templates(
    session: AsyncSession, actor_id: UUID, psychometric_test_id: UUID
) -> dict[str, WorkflowTemplate]:
    test_id = str(psychometric_test_id)
    definitions: dict[str, tuple[str, str, list[_BlockDef]]] = {
        "auto_total": (
            "Flujo 100% Automático - Entrevista Online",
            "Todo el proceso corre sin intervención humana: análisis de IA, psicométrico, "
            "examen técnico, entrevista en línea, oferta y contratación.",
            [
                (
                    BlockType.CV_RECEPTION,
                    ExecutionMode.AUTOMATIC,
                    "Recepción de CV",
                    {"require_cv": True},
                ),
                (
                    BlockType.AI_ANALYSIS,
                    ExecutionMode.AUTOMATIC,
                    "Análisis de compatibilidad IA",
                    {"min_match_score": 60},
                ),
                (
                    BlockType.SEND_MESSAGE,
                    ExecutionMode.AUTOMATIC,
                    "Invitación al proceso",
                    {"channel": "email", "template_code": "invitacion_proceso"},
                ),
                (
                    BlockType.PSYCHOMETRIC_TEST,
                    ExecutionMode.AUTOMATIC,
                    "Evaluación psicométrica",
                    {"test_id": test_id, "passing_score": 60},
                ),
                (
                    BlockType.TECHNICAL_EXAM,
                    ExecutionMode.AUTOMATIC,
                    "Examen técnico",
                    {"question_count": 5, "passing_score": 70},
                ),
                (
                    BlockType.SEND_MESSAGE,
                    ExecutionMode.AUTOMATIC,
                    "Aviso de entrevista en línea",
                    {"channel": "email", "template_code": "invitacion_entrevista_online"},
                ),
                (
                    BlockType.INTERVIEW,
                    ExecutionMode.AUTOMATIC,
                    "Entrevista en línea con RH",
                    {"interview_type": "hr", "duration_minutes": 45},
                ),
                (
                    BlockType.JOB_OFFER,
                    ExecutionMode.AUTOMATIC,
                    "Oferta laboral",
                    {"expires_in_days": 5},
                ),
                (BlockType.HIRING, ExecutionMode.AUTOMATIC, "Contratación", {}),
            ],
        ),
        "presencial": (
            "Flujo Automático + Entrevista Presencial",
            "Solo el psicométrico se envía automáticamente; la entrevista con RH se agenda y "
            "conduce de forma presencial y manual, igual que el cierre del proceso.",
            [
                (
                    BlockType.CV_RECEPTION,
                    ExecutionMode.AUTOMATIC,
                    "Recepción de CV",
                    {"require_cv": True},
                ),
                (
                    BlockType.SEND_MESSAGE,
                    ExecutionMode.AUTOMATIC,
                    "Invitación al proceso",
                    {"channel": "email", "template_code": "invitacion_proceso"},
                ),
                (
                    BlockType.PSYCHOMETRIC_TEST,
                    ExecutionMode.AUTOMATIC,
                    "Evaluación psicométrica",
                    {"test_id": test_id, "passing_score": 60},
                ),
                (
                    BlockType.INTERVIEW,
                    ExecutionMode.MANUAL,
                    "Entrevista presencial con RH",
                    {"interview_type": "hr", "duration_minutes": 60},
                ),
                (
                    BlockType.EVALUATION_CAPTURE,
                    ExecutionMode.MANUAL,
                    "Captura de evaluación de entrevista",
                    {},
                ),
                (
                    BlockType.JOB_OFFER,
                    ExecutionMode.MANUAL,
                    "Oferta laboral",
                    {"expires_in_days": 7},
                ),
                (BlockType.HIRING, ExecutionMode.MANUAL, "Contratación", {}),
            ],
        ),
        "mixto": (
            "Flujo Mixto - Revisión Manual + Evaluaciones Automáticas",
            "RH valida el CV a mano antes de arrancar la cadena automática de invitación y "
            "psicométrico; el examen técnico, la entrevista y el cierre vuelven a ser manuales.",
            [
                (
                    BlockType.CV_RECEPTION,
                    ExecutionMode.MANUAL,
                    "Revisión manual de CV",
                    {"require_cv": True},
                ),
                (
                    BlockType.AI_ANALYSIS,
                    ExecutionMode.AUTOMATIC,
                    "Análisis de compatibilidad IA",
                    {"min_match_score": 50},
                ),
                (
                    BlockType.SEND_MESSAGE,
                    ExecutionMode.AUTOMATIC,
                    "Invitación al proceso",
                    {"channel": "email", "template_code": "invitacion_proceso"},
                ),
                (
                    BlockType.PSYCHOMETRIC_TEST,
                    ExecutionMode.AUTOMATIC,
                    "Evaluación psicométrica",
                    {"test_id": test_id, "passing_score": 55},
                ),
                (
                    BlockType.TECHNICAL_EXAM,
                    ExecutionMode.MANUAL,
                    "Examen técnico (captura manual)",
                    {"question_count": 15, "passing_score": 60},
                ),
                (
                    BlockType.INTERVIEW,
                    ExecutionMode.MANUAL,
                    "Entrevista con RH",
                    {"interview_type": "hr"},
                ),
                (
                    BlockType.EVALUATION_CAPTURE,
                    ExecutionMode.MANUAL,
                    "Captura de evaluación de entrevista",
                    {},
                ),
                (
                    BlockType.JOB_OFFER,
                    ExecutionMode.MANUAL,
                    "Oferta laboral",
                    {"expires_in_days": 7},
                ),
                (BlockType.HIRING, ExecutionMode.MANUAL, "Contratación", {}),
            ],
        ),
        "manual": (
            "Flujo Manual Completo",
            "Cada etapa requiere una acción explícita de RH: sin envíos ni avances automáticos "
            "en ningún punto del proceso.",
            [
                (
                    BlockType.CV_RECEPTION,
                    ExecutionMode.MANUAL,
                    "Revisión manual de CV",
                    {"require_cv": True},
                ),
                (
                    BlockType.SEND_MESSAGE,
                    ExecutionMode.MANUAL,
                    "Invitación al proceso",
                    {"channel": "email", "template_code": "invitacion_proceso"},
                ),
                (
                    BlockType.PSYCHOMETRIC_TEST,
                    ExecutionMode.MANUAL,
                    "Evaluación psicométrica",
                    {"test_id": test_id, "passing_score": 50},
                ),
                (
                    BlockType.TECHNICAL_EXAM,
                    ExecutionMode.MANUAL,
                    "Examen técnico",
                    {"question_count": 10},
                ),
                (
                    BlockType.INTERVIEW,
                    ExecutionMode.MANUAL,
                    "Entrevista con RH",
                    {"interview_type": "hr"},
                ),
                (
                    BlockType.EVALUATION_CAPTURE,
                    ExecutionMode.MANUAL,
                    "Captura de evaluación de entrevista",
                    {},
                ),
                (
                    BlockType.JOB_OFFER,
                    ExecutionMode.MANUAL,
                    "Oferta laboral",
                    {"expires_in_days": 10},
                ),
                (BlockType.HIRING, ExecutionMode.MANUAL, "Contratación", {}),
            ],
        ),
    }

    templates: dict[str, WorkflowTemplate] = {}
    for key, (name, description, blocks) in definitions.items():
        template = WorkflowTemplate(
            tenant_id=DEMO_TENANT_ID,
            created_by=actor_id,
            name=name,
            description=description,
            status=WorkflowTemplateStatus.PUBLISHED,
        )
        session.add(template)
        await session.flush()
        for position, (block_type, mode, block_name, config) in enumerate(blocks):
            session.add(
                WorkflowTemplateBlock(
                    tenant_id=DEMO_TENANT_ID,
                    template_id=template.id,
                    position=position,
                    block_type=block_type,
                    execution_mode=mode,
                    name=block_name,
                    config=validate_block_config(block_type, config),
                )
            )
        templates[key] = template
    await session.flush()
    logger.info("seed_workflow_templates_created", count=len(templates))
    return templates


async def _seed_vacancies(
    session: AsyncSession, actor_id: UUID, templates: dict[str, WorkflowTemplate]
) -> dict[str, Vacancy]:
    now = datetime.now(UTC)
    vacancies: dict[str, Vacancy] = {}
    for entry in VACANCY_DEFS:
        vacancy = Vacancy(
            tenant_id=DEMO_TENANT_ID,
            created_by=actor_id,
            assigned_recruiter_id=actor_id,
            title=entry["title"],
            area=entry["area"],
            department=entry["department"],
            description=entry["description"],
            requirements=entry["requirements"],
            salary_min=Decimal(entry["salary_min"]),
            salary_max=Decimal(entry["salary_max"]),
            contract_type=entry["contract_type"],
            work_mode=entry["work_mode"],
            seniority=entry["seniority"],
            competencies=entry["competencies"],
            technologies=entry["technologies"],
            status=VacancyStatus.OPEN,
            opens_at=now - timedelta(days=10),
            closes_at=now + timedelta(days=30),
            workflow_template_id=templates[entry["flow"]].id,
        )
        session.add(vacancy)
        vacancies[entry["key"]] = vacancy
    await session.flush()
    logger.info("seed_vacancies_created", count=len(vacancies))
    return vacancies


async def _seed_technical_exams(
    session: AsyncSession, actor_id: UUID, vacancies: dict[str, Vacancy]
) -> dict[str, TechnicalExam]:
    exams: dict[str, TechnicalExam] = {}
    for key, title_suffix in (
        ("tec_backend", "Backend Python"),
        ("tec_frontend", "Frontend React"),
        ("tec_devops", "DevOps"),
    ):
        exam = TechnicalExam(
            tenant_id=DEMO_TENANT_ID,
            vacancy_id=vacancies[key].id,
            created_by=actor_id,
            title=f"Examen Técnico - {title_suffix}",
            description="Evaluación de fundamentos técnicos generales para el puesto.",
            question_count=len(TECH_EXAM_QUESTIONS),
            time_limit_minutes=30,
            status=ExamStatus.READY,
            source=ExamSource.MANUAL,
            questions=TECH_EXAM_QUESTIONS,
        )
        session.add(exam)
        exams[key] = exam
    await session.flush()
    logger.info("seed_technical_exams_created", count=len(exams))
    return exams


async def _seed_rules(
    session: AsyncSession, actor_id: UUID, vacancies: dict[str, Vacancy]
) -> None:
    for rule_def in RULE_DEFS:
        vacancy_key = rule_def["vacancy_key"]
        vacancy_id = vacancies[vacancy_key].id if vacancy_key is not None else None
        session.add(
            Rule(
                tenant_id=DEMO_TENANT_ID,
                vacancy_id=vacancy_id,
                created_by=actor_id,
                name=rule_def["name"],
                description=rule_def["description"],
                event_type=rule_def["event_type"],
                condition=rule_def["condition"],
                action=rule_def["action"],
            )
        )
    await session.flush()
    logger.info("seed_rules_created", count=len(RULE_DEFS))


async def _register_candidate(
    session: AsyncSession, vacancy: Vacancy, actor_id: UUID, entry: dict[str, Any]
) -> Candidate:
    candidate = Candidate(
        tenant_id=DEMO_TENANT_ID,
        vacancy_id=vacancy.id,
        full_name=entry["full_name"],
        email=entry["email"],
        phone=entry["phone"],
        whatsapp=entry["whatsapp"],
        source=entry["source"],
        ai_match_score=Decimal(entry["ai_match_score"])
        if entry["ai_match_score"] is not None
        else None,
    )
    session.add(candidate)
    await session.flush()
    session.add(
        CandidateStateHistory(
            tenant_id=DEMO_TENANT_ID,
            candidate_id=candidate.id,
            from_state=None,
            to_state=CandidateState.NEW,
            changed_by=actor_id,
            trigger=StateTrigger.MANUAL,
            comment="Registro del candidato (seed)",
        )
    )
    return candidate


def _add_psychometric_result(
    session: AsyncSession,
    candidate: Candidate,
    test: PsychometricTest,
    actor_id: UUID,
    now: datetime,
) -> None:
    session.add(
        PsychometricResult(
            tenant_id=DEMO_TENANT_ID,
            candidate_id=candidate.id,
            test_id=test.id,
            assigned_by=actor_id,
            test_name=test.name,
            instructions=test.instructions,
            time_limit_minutes=test.time_limit_minutes,
            questions_snapshot=test.questions,
            status=ResultStatus.COMPLETED,
            answers={"1": "b", "2": "a", "3": "a", "4": "a", "5": "a"},
            score=Decimal("88.00"),
            completed_at=now - timedelta(days=2),
        )
    )


def _add_exam_result(
    session: AsyncSession,
    candidate: Candidate,
    exam: TechnicalExam,
    actor_id: UUID,
    score: str,
    now: datetime,
) -> None:
    assert exam.questions is not None
    questions = exam.questions
    score_decimal = Decimal(score)
    correct_count = round(float(score_decimal) / 100 * len(questions))
    grading_detail = [
        {
            "question_id": question["id"],
            "kind": "multiple_choice",
            "earned_points": question["points"] if index < correct_count else 0,
            "max_points": question["points"],
            "correct": index < correct_count,
        }
        for index, question in enumerate(questions)
    ]
    answers = {
        str(question["id"]): question["correct_value"] if index < correct_count else "z"
        for index, question in enumerate(questions)
    }
    session.add(
        ExamResult(
            tenant_id=DEMO_TENANT_ID,
            candidate_id=candidate.id,
            exam_id=exam.id,
            assigned_by=actor_id,
            exam_title=exam.title,
            time_limit_minutes=exam.time_limit_minutes,
            questions_snapshot=questions,
            status=ExamResultStatus.GRADED,
            answers=answers,
            score=score_decimal,
            grading_detail=grading_detail,
            submitted_at=now - timedelta(days=1),
            graded_at=now - timedelta(days=1),
        )
    )


async def _add_interview(
    session: AsyncSession,
    candidate: Candidate,
    vacancy: Vacancy,
    actor_id: UUID,
    *,
    online: bool,
    status: InterviewStatus,
    scheduled_at: datetime,
    evaluation: dict[str, Any] | None = None,
) -> Interview:
    interview = Interview(
        tenant_id=DEMO_TENANT_ID,
        candidate_id=candidate.id,
        vacancy_id=vacancy.id,
        interviewer_id=actor_id,
        scheduled_by=actor_id,
        kind=InterviewKind.HR,
        status=status,
        scheduled_at=scheduled_at,
        duration_minutes=45 if online else 60,
        meeting_provider=MeetingProvider.GOOGLE_MEET if online else None,
        meeting_url="https://meet.google.com/rh-connect-demo" if online else None,
        location=None if online else "Oficina Central RH-Connect, Sala de Entrevistas 2, CDMX",
    )
    session.add(interview)
    await session.flush()
    if evaluation is not None:
        session.add(
            InterviewEvaluation(
                tenant_id=DEMO_TENANT_ID,
                interview_id=interview.id,
                evaluator_id=actor_id,
                scores=evaluation["scores"],
                overall_score=evaluation["overall_score"],
                recommendation=evaluation["recommendation"],
                strengths=evaluation.get("strengths"),
                weaknesses=evaluation.get("weaknesses"),
                comments=evaluation.get("comments"),
            )
        )
    return interview


async def _seed_candidates(
    session: AsyncSession,
    actor_id: UUID,
    vacancies: dict[str, Vacancy],
    templates: dict[str, WorkflowTemplate],
    psychometric_test: PsychometricTest,
    technical_exams: dict[str, TechnicalExam],
) -> None:
    now = datetime.now(UTC)
    engine = WorkflowEngine(session)
    hired_count = 0
    rejected_count = 0

    for index, entry in enumerate(CANDIDATE_DEFS, start=1):
        vacancy = vacancies[entry["vacancy_key"]]
        candidate = await _register_candidate(session, vacancy, actor_id, entry)
        template = templates[VACANCY_FLOW[entry["vacancy_key"]]]
        await engine.start(DEMO_TENANT_ID, candidate, template, actor_id)
        outcome = entry["outcome"]

        if outcome == "auto_complete":
            _add_psychometric_result(session, candidate, psychometric_test, actor_id, now)
            if entry["vacancy_key"] in technical_exams:
                _add_exam_result(
                    session,
                    candidate,
                    technical_exams[entry["vacancy_key"]],
                    actor_id,
                    entry["exam_score"],
                    now,
                )
            await _add_interview(
                session,
                candidate,
                vacancy,
                actor_id,
                online=True,
                status=InterviewStatus.COMPLETED,
                scheduled_at=now - timedelta(days=1),
                evaluation={
                    "scores": {"comunicacion": 5, "conocimiento_tecnico": 4, "actitud": 5},
                    "overall_score": Decimal("93.33"),
                    "recommendation": Recommendation.STRONG_YES,
                    "strengths": "Excelente dominio técnico y comunicación clara.",
                },
            )
            hired_count += 1

        elif outcome == "auto_gate_paused":
            pass  # se queda esperando revisión manual: el match de IA no alcanzó el umbral

        elif outcome == "presencial_waiting":
            _add_psychometric_result(session, candidate, psychometric_test, actor_id, now)
            await _add_interview(
                session,
                candidate,
                vacancy,
                actor_id,
                online=False,
                status=InterviewStatus.SCHEDULED,
                scheduled_at=now + timedelta(days=3 + index % 4),
            )

        elif outcome == "presencial_hired":
            _add_psychometric_result(session, candidate, psychometric_test, actor_id, now)
            await _add_interview(
                session,
                candidate,
                vacancy,
                actor_id,
                online=False,
                status=InterviewStatus.COMPLETED,
                scheduled_at=now - timedelta(days=2),
                evaluation={
                    "scores": {"comunicacion": 5, "conocimiento_tecnico": 4, "actitud": 5},
                    "overall_score": Decimal("93.33"),
                    "recommendation": Recommendation.STRONG_YES,
                    "strengths": "Muy buena actitud comercial y cierre convincente.",
                },
            )
            for _ in range(4):  # entrevista -> captura de evaluación -> oferta -> contratación
                await engine.advance(
                    DEMO_TENANT_ID, candidate.id, actor_id=actor_id, comment="Avance manual (seed)"
                )
            hired_count += 1

        elif outcome == "presencial_rejected":
            _add_psychometric_result(session, candidate, psychometric_test, actor_id, now)
            await _add_interview(
                session,
                candidate,
                vacancy,
                actor_id,
                online=False,
                status=InterviewStatus.COMPLETED,
                scheduled_at=now - timedelta(days=2),
                evaluation={
                    "scores": {"comunicacion": 2, "conocimiento_tecnico": 2, "actitud": 3},
                    "overall_score": Decimal("46.67"),
                    "recommendation": Recommendation.NO,
                    "weaknesses": "No demostró experiencia suficiente manejando cuentas clave.",
                },
            )
            await engine.advance(
                DEMO_TENANT_ID,
                candidate.id,
                actor_id=actor_id,
                comment="Entrevista completada (seed)",
            )
            instance, _steps = await engine.get_instance(DEMO_TENANT_ID, candidate.id)
            instance.status = WorkflowInstanceStatus.CANCELLED
            instance.current_position = None
            instance.completed_at = now
            from_state = candidate.state
            candidate.state = CandidateState.REJECTED
            candidate.state_updated_at = now
            session.add(
                CandidateStateHistory(
                    tenant_id=DEMO_TENANT_ID,
                    candidate_id=candidate.id,
                    from_state=from_state,
                    to_state=CandidateState.REJECTED,
                    changed_by=actor_id,
                    trigger=StateTrigger.MANUAL,
                    comment="Rechazo manual tras entrevista con retroalimentación negativa (seed)",
                )
            )
            rejected_count += 1

        elif outcome == "mixto_waiting_cv":
            pass  # esperando revisión manual de CV, primer bloque del flujo mixto

        elif outcome == "mixto_cv_approved_continues":
            await engine.advance(
                DEMO_TENANT_ID,
                candidate.id,
                actor_id=actor_id,
                comment="CV aprobado manualmente (seed)",
            )
            _add_psychometric_result(session, candidate, psychometric_test, actor_id, now)

        elif outcome == "manual_waiting_cv":
            pass  # flujo 100% manual: esperando el primer paso (revisión de CV)

    await session.flush()
    logger.info(
        "seed_candidates_created",
        count=len(CANDIDATE_DEFS),
        hired=hired_count,
        rejected=rejected_count,
    )


if __name__ == "__main__":
    asyncio.run(seed())
