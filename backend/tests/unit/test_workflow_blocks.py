import pytest

from app.modules.candidates.models import CandidateState
from app.modules.workflows.blocks import (
    state_on_activate,
    state_on_complete,
    validate_block_config,
)
from app.modules.workflows.exceptions import InvalidBlockConfigError
from app.modules.workflows.models import BlockType


def test_valid_config_is_normalized_with_defaults() -> None:
    config = validate_block_config(BlockType.TECHNICAL_EXAM, {"question_count": 25})

    assert config == {"question_count": 25, "passing_score": None}


def test_unknown_config_key_rejected() -> None:
    with pytest.raises(InvalidBlockConfigError) as exc_info:
        validate_block_config(BlockType.SEND_MESSAGE, {"template_code": "x", "typo_key": 1})

    details = exc_info.value.details
    assert details is not None and details["block_type"] == "send_message"


def test_send_message_requires_template_code() -> None:
    with pytest.raises(InvalidBlockConfigError):
        validate_block_config(BlockType.SEND_MESSAGE, {})


def test_document_request_requires_documents() -> None:
    with pytest.raises(InvalidBlockConfigError):
        validate_block_config(BlockType.DOCUMENT_REQUEST, {"documents": []})


def test_interview_activation_state_depends_on_config() -> None:
    assert (
        state_on_activate(BlockType.INTERVIEW, {"interview_type": "hr"})
        == CandidateState.HR_INTERVIEW
    )
    assert (
        state_on_activate(BlockType.INTERVIEW, {"interview_type": "technical"})
        == CandidateState.TECHNICAL_INTERVIEW
    )


def test_funnel_state_mapping() -> None:
    assert state_on_activate(BlockType.SEND_MESSAGE, {}) == CandidateState.INVITED
    assert (
        state_on_activate(BlockType.PSYCHOMETRIC_TEST, {})
        == CandidateState.PSYCHOMETRIC_PENDING
    )
    assert (
        state_on_complete(BlockType.PSYCHOMETRIC_TEST, {}) == CandidateState.PSYCHOMETRIC_DONE
    )
    assert state_on_activate(BlockType.JOB_OFFER, {}) == CandidateState.JOB_OFFER
    assert state_on_complete(BlockType.HIRING, {}) == CandidateState.HIRED
    assert state_on_complete(BlockType.REJECTION, {}) == CandidateState.REJECTED
    # Bloques que no mueven el embudo.
    assert state_on_activate(BlockType.CV_RECEPTION, {}) is None
    assert state_on_complete(BlockType.AI_ANALYSIS, {}) is None


def test_every_block_type_has_config_schema() -> None:
    minimal_configs = {
        BlockType.SEND_MESSAGE: {"template_code": "invitacion"},
        BlockType.DOCUMENT_REQUEST: {"documents": ["cv"]},
    }
    for block_type in BlockType:
        config = minimal_configs.get(block_type, {})
        assert isinstance(validate_block_config(block_type, config), dict)
