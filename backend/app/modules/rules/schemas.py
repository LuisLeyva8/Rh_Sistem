from datetime import datetime
from typing import Annotated, Any, Literal, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.core.pagination import PageParams
from app.modules.candidates.models import CandidateState
from app.modules.rules.conditions import Condition
from app.modules.rules.models import RuleEventType, RuleOutcome
from app.modules.workflows.blocks import MessageChannel


class TransitionStateAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["transition_state"]
    to_state: CandidateState


class AdvanceWorkflowAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["advance_workflow"]


class AnalyzeCvAction(BaseModel):
    """(Re)encola el análisis IA del CV — el mismo job que dispara la subida
    de CV o el botón manual `POST /ai-analysis`."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["analyze_cv"]


class SendMessageAction(BaseModel):
    """Acción de mensajería: en la Fase 4 solo queda registrada en la
    bitácora (outcome `skipped`); el envío real llega con la Fase 8."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["send_message"]
    channel: MessageChannel = MessageChannel.EMAIL
    template_code: str = Field(min_length=1, max_length=100)


RuleAction = Annotated[
    Union[TransitionStateAction, AdvanceWorkflowAction, AnalyzeCvAction, SendMessageAction],  # noqa: UP007
    Field(discriminator="type"),
]

action_adapter: TypeAdapter[RuleAction] = TypeAdapter(RuleAction)


class RuleFilterParams(PageParams):
    event_type: RuleEventType | None = None
    is_active: bool | None = None


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    vacancy_id: UUID | None = None
    event_type: RuleEventType
    condition: Condition
    action: RuleAction
    is_active: bool = True


class RuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    vacancy_id: UUID | None = None
    condition: Condition | None = None
    action: RuleAction | None = None
    is_active: bool | None = None


class RuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    vacancy_id: UUID | None
    created_by: UUID
    name: str
    description: str | None
    event_type: RuleEventType
    condition: dict[str, Any]
    action: dict[str, Any]
    is_active: bool
    created_at: datetime


class ExecutionLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rule_id: UUID
    candidate_id: UUID
    outcome: RuleOutcome
    detail: str | None
    created_at: datetime
