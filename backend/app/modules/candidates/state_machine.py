"""Máquina de estados del candidato.

Reglas de la Fase 3 (el motor de workflow de la Fase 4 restringirá
adicionalmente según el flujo configurado por vacante):
- Avance solo hacia adelante en la secuencia del embudo (se permite saltar
  etapas: no toda vacante aplica examen técnico, por ejemplo).
- REJECTED es alcanzable desde cualquier estado activo.
- HIRED solo desde JOB_OFFER.
- HIRED es terminal: no admite más transiciones.
- REJECTED se puede reabrir hacia cualquier estado del embudo (permite
  corregir un rechazo por error); para llegar a HIRED debe repasar por
  JOB_OFFER igual que cualquier otro candidato.
"""
from app.modules.candidates.exceptions import InvalidStateTransitionError
from app.modules.candidates.models import CandidateState

FUNNEL_ORDER: tuple[CandidateState, ...] = (
    CandidateState.NEW,
    CandidateState.INVITED,
    CandidateState.PSYCHOMETRIC_PENDING,
    CandidateState.PSYCHOMETRIC_DONE,
    CandidateState.TECHNICAL_EXAM,
    CandidateState.HR_INTERVIEW,
    CandidateState.TECHNICAL_INTERVIEW,
    CandidateState.JOB_OFFER,
)

TERMINAL_STATES: frozenset[CandidateState] = frozenset({CandidateState.HIRED})

_FUNNEL_INDEX = {state: index for index, state in enumerate(FUNNEL_ORDER)}


def validate_transition(from_state: CandidateState, to_state: CandidateState) -> None:
    """Lanza InvalidStateTransitionError si la transición no está permitida."""
    if to_state == from_state:
        raise InvalidStateTransitionError(from_state, to_state, "already in that state")
    if from_state in TERMINAL_STATES:
        raise InvalidStateTransitionError(from_state, to_state, "terminal state reached")
    if to_state == CandidateState.REJECTED:
        return
    if to_state == CandidateState.HIRED:
        if from_state != CandidateState.JOB_OFFER:
            raise InvalidStateTransitionError(
                from_state, to_state, "hiring requires an accepted job offer"
            )
        return
    if from_state == CandidateState.REJECTED:
        return
    if _FUNNEL_INDEX[to_state] < _FUNNEL_INDEX[from_state]:
        raise InvalidStateTransitionError(from_state, to_state, "backward moves not allowed")
