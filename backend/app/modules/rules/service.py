from __future__ import annotations

import builtins
from uuid import UUID

import structlog

from app.core.pagination import PageParams
from app.modules.rules.exceptions import RuleNotFoundError
from app.modules.rules.models import Rule, RuleEventType, RuleExecutionLog
from app.modules.rules.repository import RuleRepository
from app.modules.rules.schemas import RuleCreate, RuleUpdate
from app.modules.users.models import AppUser
from app.modules.vacancies.exceptions import VacancyNotFoundError
from app.modules.vacancies.repository import VacancyRepository

logger = structlog.get_logger(__name__)


class RuleService:
    def __init__(self, rules: RuleRepository, vacancies: VacancyRepository) -> None:
        self._rules = rules
        self._vacancies = vacancies

    async def _validate_vacancy(self, tenant_id: UUID, vacancy_id: UUID) -> None:
        if await self._vacancies.get(tenant_id, vacancy_id) is None:
            raise VacancyNotFoundError()

    async def create(self, tenant_id: UUID, actor: AppUser, data: RuleCreate) -> Rule:
        if data.vacancy_id is not None:
            await self._validate_vacancy(tenant_id, data.vacancy_id)
        rule = Rule(
            tenant_id=tenant_id,
            created_by=actor.id,
            vacancy_id=data.vacancy_id,
            name=data.name,
            description=data.description,
            event_type=data.event_type,
            condition=data.condition.model_dump(mode="json", exclude_none=True),
            action=data.action.model_dump(mode="json"),
            is_active=data.is_active,
        )
        created = await self._rules.add(rule)
        logger.info("rule_created", rule_id=str(created.id), tenant_id=str(tenant_id))
        return created

    async def get(self, tenant_id: UUID, rule_id: UUID) -> Rule:
        rule = await self._rules.get(tenant_id, rule_id)
        if rule is None:
            raise RuleNotFoundError()
        return rule

    async def list(
        self,
        tenant_id: UUID,
        params: PageParams,
        *,
        event_type: RuleEventType | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[Rule], int]:
        return await self._rules.list(
            tenant_id,
            event_type=event_type,
            is_active=is_active,
            limit=params.size,
            offset=params.offset,
        )

    async def update(self, tenant_id: UUID, rule_id: UUID, data: RuleUpdate) -> Rule:
        rule = await self.get(tenant_id, rule_id)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("vacancy_id") is not None:
            await self._validate_vacancy(tenant_id, changes["vacancy_id"])
        if data.condition is not None:
            changes["condition"] = data.condition.model_dump(mode="json", exclude_none=True)
        if data.action is not None:
            changes["action"] = data.action.model_dump(mode="json")
        for field, value in changes.items():
            setattr(rule, field, value)
        await self._rules.flush()
        return rule

    async def delete(self, tenant_id: UUID, rule_id: UUID) -> None:
        rule = await self.get(tenant_id, rule_id)
        await self._rules.delete(rule)

    async def executions(
        self, tenant_id: UUID, rule_id: UUID
    ) -> builtins.list[RuleExecutionLog]:
        await self.get(tenant_id, rule_id)
        return await self._rules.list_logs(tenant_id, rule_id)
