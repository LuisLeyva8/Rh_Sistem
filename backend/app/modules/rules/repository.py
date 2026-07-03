from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidates.models import Candidate
from app.modules.candidates.state_machine import TERMINAL_STATES
from app.modules.rules.models import Rule, RuleEventType, RuleExecutionLog


class RuleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, rule: Rule) -> Rule:
        self._session.add(rule)
        await self._session.flush()
        await self._session.refresh(rule)
        return rule

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, rule_id: UUID) -> Rule | None:
        result = await self._session.scalars(
            select(Rule).where(Rule.id == rule_id, Rule.tenant_id == tenant_id)
        )
        return result.first()

    async def list(
        self,
        tenant_id: UUID,
        *,
        event_type: RuleEventType | None,
        is_active: bool | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Rule], int]:
        query = select(Rule).where(Rule.tenant_id == tenant_id)
        if event_type is not None:
            query = query.where(Rule.event_type == event_type)
        if is_active is not None:
            query = query.where(Rule.is_active == is_active)
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.scalars(
            query.order_by(Rule.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0

    async def delete(self, rule: Rule) -> None:
        await self._session.delete(rule)
        await self._session.flush()

    async def list_active(
        self, tenant_id: UUID, event_type: RuleEventType
    ) -> builtins.list[Rule]:
        result = await self._session.scalars(
            select(Rule)
            .where(
                Rule.tenant_id == tenant_id,
                Rule.event_type == event_type,
                Rule.is_active.is_(True),
            )
            .order_by(Rule.created_at.asc())
        )
        return list(result)

    async def list_open_candidates(
        self, tenant_id: UUID, vacancy_id: UUID | None
    ) -> builtins.list[Candidate]:
        """Candidatos en estados no terminales, para evaluación de reglas
        temporales."""
        query = select(Candidate).where(
            Candidate.tenant_id == tenant_id,
            Candidate.state.notin_(list(TERMINAL_STATES)),
        )
        if vacancy_id is not None:
            query = query.where(Candidate.vacancy_id == vacancy_id)
        result = await self._session.scalars(query)
        return list(result)

    async def has_execution(self, rule_id: UUID, candidate_id: UUID) -> bool:
        result = await self._session.scalar(
            select(
                exists().where(
                    RuleExecutionLog.rule_id == rule_id,
                    RuleExecutionLog.candidate_id == candidate_id,
                )
            )
        )
        return bool(result)

    def add_log(self, entry: RuleExecutionLog) -> None:
        self._session.add(entry)

    async def list_logs(
        self, tenant_id: UUID, rule_id: UUID
    ) -> builtins.list[RuleExecutionLog]:
        result = await self._session.scalars(
            select(RuleExecutionLog)
            .where(
                RuleExecutionLog.rule_id == rule_id,
                RuleExecutionLog.tenant_id == tenant_id,
            )
            .order_by(RuleExecutionLog.created_at.desc())
        )
        return list(result)
