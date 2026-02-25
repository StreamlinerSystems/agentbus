import uuid
from datetime import datetime

from pydantic import BaseModel, model_validator


# --- Agents ---


class RegisterRequest(BaseModel):
    name: str
    role: str
    team: str
    capabilities: dict | None = None
    meta: dict | None = None


class RegisterResponse(BaseModel):
    agent_id: uuid.UUID
    ttl_seconds: int


class HeartbeatResponse(BaseModel):
    ok: bool = True
    ttl_seconds: int


class AgentInfo(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    team: str
    capabilities: dict | None = None
    online: bool
    last_heartbeat_at: datetime


class DirectoryResponse(BaseModel):
    agents: list[AgentInfo]


class RolesResponse(BaseModel):
    roles: list[str]


class TeamsResponse(BaseModel):
    teams: list[str]


# --- Work Items ---


class ItemTarget(BaseModel):
    agent_id: uuid.UUID | None = None
    role: str | None = None
    team: str | None = None

    @model_validator(mode="after")
    def exactly_one_target(self):
        set_fields = sum(1 for v in [self.agent_id, self.role, self.team] if v is not None)
        if set_fields != 1:
            raise ValueError("Exactly one of agent_id, role, or team must be set")
        return self


class SendItemRequest(BaseModel):
    kind: str
    title: str
    body: str
    priority: int = 0
    target: ItemTarget
    created_by_agent_id: uuid.UUID | None = None
    payload: dict | None = None


class SendItemResponse(BaseModel):
    work_item_id: uuid.UUID


class WorkItemInfo(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    body: str
    payload: dict | None = None
    priority: int
    status: str
    created_by_agent_id: uuid.UUID | None = None
    created_at: datetime


class PollResponse(BaseModel):
    items: list[WorkItemInfo]


class AckRequest(BaseModel):
    agent_id: uuid.UUID
    note: str | None = None


class OkResponse(BaseModel):
    ok: bool = True
