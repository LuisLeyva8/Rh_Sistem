"""Importa todos los models.py de cada módulo para poblar el registry de
mappers de SQLAlchemy (Base.metadata). Necesario en cualquier proceso que
haga flush/autogenerate sin haber cargado ya el árbol completo de imports
de la app (alembic, worker arq)."""

from app.modules.analytics import models as _analytics_models  # noqa: F401
from app.modules.audit import models as _audit_models  # noqa: F401
from app.modules.candidate_portal import models as _candidate_portal_models  # noqa: F401
from app.modules.candidates import models as _candidates_models  # noqa: F401
from app.modules.company_profile import models as _company_profile_models  # noqa: F401
from app.modules.documents import models as _documents_models  # noqa: F401
from app.modules.exams import models as _exams_models  # noqa: F401
from app.modules.ai import models as _ai_models  # noqa: F401
from app.modules.interviews import models as _interviews_models  # noqa: F401
from app.modules.job_applications import models as _job_applications_models  # noqa: F401
from app.modules.messaging import models as _messaging_models  # noqa: F401
from app.modules.proctoring import models as _proctoring_models  # noqa: F401
from app.modules.psychometrics import models as _psychometrics_models  # noqa: F401
from app.modules.rules import models as _rules_models  # noqa: F401
from app.modules.tenants import models as _tenants_models  # noqa: F401
from app.modules.users import models as _users_models  # noqa: F401
from app.modules.vacancies import models as _vacancies_models  # noqa: F401
from app.modules.workflows import models as _workflows_models  # noqa: F401
