"""Transición programática del candidato (workflow, psicométricos, portal).

A diferencia de la transición manual del RH (CandidateService.transition),
aquí el embudo solo avanza: si el candidato ya está en esa etapa o más
adelante, se omite sin error. Una transición realmente inválida (ej.
contratar sin oferta) sí lanza: es un error de diseño del flujo.
"""
from datetime import UTC, datetime
from uuid import UUID

from app.modules.candidates.models import (
    Candidate,
    CandidateState,
    CandidateStateHistory,
    StateTrigger,
)
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.state_machine import (
    FUNNEL_ORDER,
    TERMINAL_STATES,
    validate_transition,
)

_FUNNEL_INDEX = {state: index for index, state in enumerate(FUNNEL_ORDER)}


def apply_forward_transition(
    candidates: CandidateRepository,
    candidate: Candidate,
    target: CandidateState | None,
    *,
    trigger: StateTrigger,
    changed_by: UUID | None,
    comment: str,
) -> bool:
    """Devuelve True si transicionó; False si se omitió (sin objetivo, etapa
    ya alcanzada o estado terminal). REJECTED también se omite aquí: solo
    la transición manual del RH puede reabrir a un candidato rechazado."""
    if (
        target is None
        or candidate.state in TERMINAL_STATES
        or candidate.state == CandidateState.REJECTED
        or candidate.state == target
    ):
        return False
    if target in _FUNNEL_INDEX and _FUNNEL_INDEX[target] <= _FUNNEL_INDEX[candidate.state]:
        return False
    validate_transition(candidate.state, target)

    from_state = candidate.state
    candidate.state = target
    candidate.state_updated_at = datetime.now(UTC)
    candidates.add_history(
        CandidateStateHistory(
            tenant_id=candidate.tenant_id,
            candidate_id=candidate.id,
            from_state=from_state,
            to_state=target,
            changed_by=changed_by,
            trigger=trigger,
            comment=comment,
        )
    )
    return True
