import pytest

from app.modules.candidates.exceptions import InvalidStateTransitionError
from app.modules.candidates.models import CandidateState
from app.modules.candidates.state_machine import validate_transition


def test_forward_transition_allowed() -> None:
    validate_transition(CandidateState.NEW, CandidateState.INVITED)


def test_skipping_stages_allowed() -> None:
    validate_transition(CandidateState.PSYCHOMETRIC_DONE, CandidateState.HR_INTERVIEW)


def test_backward_transition_rejected() -> None:
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(CandidateState.HR_INTERVIEW, CandidateState.INVITED)


def test_same_state_rejected() -> None:
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(CandidateState.NEW, CandidateState.NEW)


def test_reject_allowed_from_any_active_state() -> None:
    for state in (CandidateState.NEW, CandidateState.TECHNICAL_INTERVIEW):
        validate_transition(state, CandidateState.REJECTED)


def test_hire_only_from_job_offer() -> None:
    validate_transition(CandidateState.JOB_OFFER, CandidateState.HIRED)
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(CandidateState.HR_INTERVIEW, CandidateState.HIRED)


def test_terminal_states_are_final() -> None:
    for terminal in (CandidateState.HIRED, CandidateState.REJECTED):
        with pytest.raises(InvalidStateTransitionError):
            validate_transition(terminal, CandidateState.INVITED)
