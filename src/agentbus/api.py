import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from agentbus import crud
from agentbus.config import settings
from agentbus.db import get_session
from agentbus.schemas import (
    AckRequest,
    AgentInfo,
    DirectoryResponse,
    HeartbeatResponse,
    OkResponse,
    PollResponse,
    RegisterRequest,
    RegisterResponse,
    RolesResponse,
    SendItemRequest,
    SendItemResponse,
    TeamsResponse,
    WorkItemInfo,
)

router = APIRouter(prefix="/v1")


# ── Agents ──────────────────────────────────────────────────────────────


@router.post("/agents/register", response_model=RegisterResponse)
async def register_agent(req: RegisterRequest, session: AsyncSession = Depends(get_session)):
    agent = await crud.register_agent(
        session,
        name=req.name,
        role=req.role,
        team=req.team,
        capabilities=req.capabilities,
        meta=req.meta,
    )
    return RegisterResponse(agent_id=agent.id, ttl_seconds=settings.agent_ttl_seconds)


@router.post("/agents/{agent_id}/heartbeat", response_model=HeartbeatResponse)
async def heartbeat(agent_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    agent = await crud.heartbeat_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return HeartbeatResponse(ttl_seconds=settings.agent_ttl_seconds)


@router.post("/agents/{agent_id}/unregister", response_model=OkResponse)
async def unregister(agent_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    deleted = await crud.unregister_agent(session, agent_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Agent not found")
    return OkResponse()


@router.get("/agents", response_model=DirectoryResponse)
async def list_agents(
    role: str | None = Query(None),
    team: str | None = Query(None),
    online_only: bool = Query(True),
    session: AsyncSession = Depends(get_session),
):
    agents_with_status = await crud.list_agents(session, role=role, team=team, online_only=online_only)
    return DirectoryResponse(
        agents=[
            AgentInfo(
                id=a.id,
                name=a.name,
                role=a.role,
                team=a.team,
                capabilities=a.capabilities,
                online=online,
                last_heartbeat_at=a.last_heartbeat_at,
            )
            for a, online in agents_with_status
        ]
    )


@router.get("/agents/roles", response_model=RolesResponse)
async def list_roles(session: AsyncSession = Depends(get_session)):
    roles = await crud.list_roles(session)
    return RolesResponse(roles=roles)


@router.get("/agents/teams", response_model=TeamsResponse)
async def list_teams(session: AsyncSession = Depends(get_session)):
    teams = await crud.list_teams(session)
    return TeamsResponse(teams=teams)


# ── Work Items ──────────────────────────────────────────────────────────


@router.post("/work-items", response_model=SendItemResponse)
async def send_work_item(req: SendItemRequest, session: AsyncSession = Depends(get_session)):
    item = await crud.create_work_item(
        session,
        kind=req.kind,
        title=req.title,
        body=req.body,
        priority=req.priority,
        target_agent_id=req.target.agent_id,
        target_role=req.target.role,
        target_team=req.target.team,
        created_by_agent_id=req.created_by_agent_id,
        payload=req.payload,
    )
    return SendItemResponse(work_item_id=item.id)


@router.get("/work-items/poll", response_model=PollResponse)
async def poll_work_items(
    agent_id: uuid.UUID = Query(...),
    max_items: int = Query(10, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    items = await crud.poll_work_items(session, agent_id=agent_id, max_items=max_items)
    return PollResponse(
        items=[
            WorkItemInfo(
                id=i.id,
                kind=i.kind,
                title=i.title,
                body=i.body,
                payload=i.payload,
                priority=i.priority,
                status=i.status,
                created_by_agent_id=i.created_by_agent_id,
                created_at=i.created_at,
            )
            for i in items
        ]
    )


@router.get("/work-items/{work_item_id}", response_model=WorkItemInfo)
async def get_work_item(work_item_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    item = await crud.get_work_item(session, work_item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Work item not found")
    return WorkItemInfo(
        id=item.id,
        kind=item.kind,
        title=item.title,
        body=item.body,
        payload=item.payload,
        priority=item.priority,
        status=item.status,
        created_by_agent_id=item.created_by_agent_id,
        created_at=item.created_at,
    )


@router.post("/work-items/{work_item_id}/ack", response_model=OkResponse)
async def ack_work_item(
    work_item_id: uuid.UUID,
    req: AckRequest,
    session: AsyncSession = Depends(get_session),
):
    ok = await crud.ack_work_item(session, work_item_id=work_item_id, agent_id=req.agent_id, note=req.note)
    if not ok:
        raise HTTPException(status_code=404, detail="Work item not found")
    return OkResponse()
