"""Motor de ejecución de workflows.

Al registrar un candidato en una vacante con plantilla asignada se crea una
instancia con snapshot inmutable de los bloques. Avanzar pasos dispara
transiciones de la máquina de estados con trigger `workflow`:

- Pasos `automatic` se completan en cadena (sus ejecutores reales — IA,
  mensajería, exámenes — se conectan en las Fases 5-8).
- Pasos `manual` esperan a que RH llame `advance` (completar) o `skip`.
- El embudo solo avanza: si el candidato ya está en/adelante de la etapa que
  el bloque dispararía, la transición se omite sin error.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidates.models import Candidate, CandidateState, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.state_machine import TERMINAL_STATES
from app.modules.candidates.transitions import apply_forward_transition
from app.modules.workflows.blocks import state_on_activate, state_on_complete
from app.modules.workflows.exceptions import (
    WorkflowInstanceNotFoundError,
    WorkflowNotAdvanceableError,
)
from app.modules.workflows.models import (
    ExecutionMode,
    WorkflowInstance,
    WorkflowInstanceStatus,
    WorkflowInstanceStep,
    WorkflowStepStatus,
    WorkflowTemplate,
)
from app.modules.workflows.repository import (
    WorkflowInstanceRepository,
    WorkflowTemplateRepository,
)

logger = structlog.get_logger(__name__)


class WorkflowEngine:
    def __init__(self, session: AsyncSession) -> None:
        self._templates = WorkflowTemplateRepository(session)
        self._instances = WorkflowInstanceRepository(session)
        self._candidates = CandidateRepository(session)

    # ------------------------------------------------------------------ #
    # Creación de instancia (hook del registro de candidato)
    # ------------------------------------------------------------------ #

    async def start(
        self,
        tenant_id: UUID,
        candidate: Candidate,
        template: WorkflowTemplate,
        actor_id: UUID | None,
    ) -> WorkflowInstance | None:
        blocks = await self._templates.list_blocks(tenant_id, template.id)
        if not blocks:
            logger.warning(
                "workflow_start_skipped_no_blocks",
                template_id=str(template.id),
                candidate_id=str(candidate.id),
            )
            return None

        snapshot: dict[str, Any] = {
            "template_id": str(template.id),
            "name": template.name,
            "version": template.version,
            "blocks": [
                {
                    "position": block.position,
                    "block_type": block.block_type.value,
                    "execution_mode": block.execution_mode.value,
                    "name": block.name,
                    "config": block.config,
                }
                for block in blocks
            ],
        }
        instance = await self._instances.add(
            WorkflowInstance(
                tenant_id=tenant_id,
                candidate_id=candidate.id,
                vacancy_id=candidate.vacancy_id,
                template_id=template.id,
                template_name=template.name,
                template_version=template.version,
                snapshot=snapshot,
            )
        )
        steps = [
            WorkflowInstanceStep(
                tenant_id=tenant_id,
                instance_id=instance.id,
                position=block.position,
                block_type=block.block_type,
                execution_mode=block.execution_mode,
                name=block.name,
                config=block.config,
            )
            for block in blocks
        ]
        self._instances.add_steps(steps)
        await self._instances.flush()

        await self._run_chain(instance, steps, candidate, actor_id, start_position=0)
        logger.info(
            "workflow_instance_started",
            instance_id=str(instance.id),
            candidate_id=str(candidate.id),
            template_id=str(template.id),
        )
        return instance

    # ------------------------------------------------------------------ #
    # Consulta y avance
    # ------------------------------------------------------------------ #

    async def get_instance(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> tuple[WorkflowInstance, list[WorkflowInstanceStep]]:
        instance = await self._instances.get_by_candidate(tenant_id, candidate_id)
        if instance is None:
            raise WorkflowInstanceNotFoundError()
        steps = await self._instances.list_steps(tenant_id, instance.id)
        return instance, steps

    async def advance(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        actor_id: UUID | None,
        comment: str | None = None,
        skip_step: bool = False,
    ) -> tuple[WorkflowInstance, list[WorkflowInstanceStep]]:
        """Completa (o salta) el paso manual activo y encadena los
        automáticos siguientes hasta el próximo paso manual o el final."""
        instance, steps = await self.get_instance(tenant_id, candidate_id)
        if instance.status != WorkflowInstanceStatus.ACTIVE:
            raise WorkflowNotAdvanceableError(f"instance is {instance.status.value}")

        step = self._active_step(instance, steps)
        candidate = await self._candidates.get(tenant_id, candidate_id)
        if candidate is None:
            raise WorkflowInstanceNotFoundError()

        now = datetime.now(UTC)
        if skip_step:
            step.status = WorkflowStepStatus.SKIPPED
        else:
            self._apply_state(
                candidate,
                state_on_complete(step.block_type, step.config),
                actor_id,
                f"Workflow '{instance.template_name}': paso '{step.name}' completado",
            )
            step.status = WorkflowStepStatus.COMPLETED
        step.completed_at = now
        step.completed_by = actor_id
        step.comment = comment

        await self._run_chain(
            instance, steps, candidate, actor_id, start_position=step.position + 1
        )
        await self._instances.flush()
        return instance, steps

    # ------------------------------------------------------------------ #
    # Internos
    # ------------------------------------------------------------------ #

    def _active_step(
        self, instance: WorkflowInstance, steps: list[WorkflowInstanceStep]
    ) -> WorkflowInstanceStep:
        for step in steps:
            if (
                step.position == instance.current_position
                and step.status == WorkflowStepStatus.ACTIVE
            ):
                return step
        raise WorkflowNotAdvanceableError("no active step waiting for action")

    async def _run_chain(
        self,
        instance: WorkflowInstance,
        steps: list[WorkflowInstanceStep],
        candidate: Candidate,
        actor_id: UUID | None,
        *,
        start_position: int,
    ) -> None:
        now = datetime.now(UTC)
        for step in steps:
            if step.position < start_position or step.status != WorkflowStepStatus.PENDING:
                continue
            if candidate.state in TERMINAL_STATES:
                step.status = WorkflowStepStatus.SKIPPED
                continue

            step.started_at = now
            self._apply_state(
                candidate,
                state_on_activate(step.block_type, step.config),
                actor_id,
                f"Workflow '{instance.template_name}': paso '{step.name}' iniciado",
            )
            if step.execution_mode == ExecutionMode.MANUAL:
                step.status = WorkflowStepStatus.ACTIVE
                instance.current_position = step.position
                return
            # Automático: sin ejecutor real todavía (Fases 5-8), se completa
            # de inmediato dejando su efecto en el embudo.
            self._apply_state(
                candidate,
                state_on_complete(step.block_type, step.config),
                actor_id,
                f"Workflow '{instance.template_name}': paso '{step.name}' completado",
            )
            step.status = WorkflowStepStatus.COMPLETED
            step.completed_at = now

        instance.status = WorkflowInstanceStatus.COMPLETED
        instance.current_position = None
        instance.completed_at = now
        logger.info(
            "workflow_instance_completed",
            instance_id=str(instance.id),
            candidate_id=str(candidate.id),
        )

    def _apply_state(
        self,
        candidate: Candidate,
        target: CandidateState | None,
        actor_id: UUID | None,
        comment: str,
    ) -> None:
        """Transiciona al candidato si el bloque lo pide y el embudo lo
        permite (ver transitions.apply_forward_transition)."""
        apply_forward_transition(
            self._candidates,
            candidate,
            target,
            trigger=StateTrigger.WORKFLOW,
            changed_by=actor_id,
            comment=comment,
        )


async def complete_matching_step(
    session: AsyncSession,
    tenant_id: UUID,
    candidate_id: UUID,
    *,
    block_type: BlockType,
    score: float | None,
    comment: str,
) -> bool:
    """Ejecutor genérico de bloques con resultado evaluable (psicométrico,
    examen técnico): si el paso activo del workflow es del tipo dado, lo
    completa y encadena. Con `passing_score` en la config y score menor, el
    paso queda activo — la decisión (rechazar o avanzar) es del RH.

    Devuelve True si avanzó el workflow."""
    engine = WorkflowEngine(session)
    try:
        instance, steps = await engine.get_instance(tenant_id, candidate_id)
    except WorkflowInstanceNotFoundError:
        return False
    if instance.status != WorkflowInstanceStatus.ACTIVE:
        return False
    step = next(
        (
            s
            for s in steps
            if s.position == instance.current_position
            and s.status == WorkflowStepStatus.ACTIVE
        ),
        None,
    )
    if step is None or step.block_type != block_type:
        return False
    passing = step.config.get("passing_score")
    if passing is not None and (score is None or score < float(passing)):
        logger.info(
            "workflow_step_kept_active_below_passing_score",
            candidate_id=str(candidate_id),
            block_type=block_type.value,
            score=score,
            passing_score=passing,
        )
        return False
    await engine.advance(tenant_id, candidate_id, actor_id=None, comment=comment)
    return True
