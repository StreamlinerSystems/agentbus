import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, delete, distinct, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agentbus.config import settings
from agentbus.models import Agent, WorkItem


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _online_cutoff() -> datetime:
    return _utcnow() - timedelta(seconds=settings.agent_ttl_seconds)


def _is_online(agent: Agent) -> bool:
    return agent.last_heartbeat_at >= _online_cutoff()


# ── Agents ──────────────────────────────────────────────────────────────


async def register_agent(
    session: AsyncSession,
    *,
    name: str,
    role: str,
    team: str,
    capabilities: dict | None = None,
    meta: dict | None = None,
) -> Agent:
    agent = Agent(name=name, role=role, team=team, capabilities=capabilities, meta=meta)
    session.add(agent)
    await session.commit()
    await session.refresh(agent)
    return agent


async def heartbeat_agent(session: AsyncSession, agent_id: uuid.UUID) -> Agent | None:
    result = await session.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if agent is None:
        return None
    agent.last_heartbeat_at = _utcnow()
    await session.commit()
    await session.refresh(agent)
    return agent


async def unregister_agent(session: AsyncSession, agent_id: uuid.UUID) -> bool:
    result = await session.execute(delete(Agent).where(Agent.id == agent_id))
    await session.commit()
    return result.rowcount > 0


async def list_agents(
    session: AsyncSession,
    *,
    role: str | None = None,
    team: str | None = None,
    online_only: bool = True,
) -> list[tuple[Agent, bool]]:
    stmt: Select = select(Agent)
    if role:
        stmt = stmt.where(Agent.role == role)
    if team:
        stmt = stmt.where(Agent.team == team)
    if online_only:
        stmt = stmt.where(Agent.last_heartbeat_at >= _online_cutoff())
    result = await session.execute(stmt.order_by(Agent.name))
    agents = result.scalars().all()
    return [(a, _is_online(a)) for a in agents]


async def list_roles(session: AsyncSession) -> list[str]:
    result = await session.execute(
        select(distinct(Agent.role)).where(Agent.last_heartbeat_at >= _online_cutoff()).order_by(Agent.role)
    )
    return list(result.scalars().all())


async def list_teams(session: AsyncSession) -> list[str]:
    result = await session.execute(
        select(distinct(Agent.team)).where(Agent.last_heartbeat_at >= _online_cutoff()).order_by(Agent.team)
    )
    return list(result.scalars().all())


# ── Work Items ──────────────────────────────────────────────────────────


async def create_work_item(
    session: AsyncSession,
    *,
    kind: str,
    title: str,
    body: str,
    priority: int = 0,
    target_agent_id: uuid.UUID | None = None,
    target_role: str | None = None,
    target_team: str | None = None,
    created_by_agent_id: uuid.UUID | None = None,
    payload: dict | None = None,
) -> WorkItem:
    item = WorkItem(
        kind=kind,
        title=title,
        body=body,
        priority=priority,
        target_agent_id=target_agent_id,
        target_role=target_role,
        target_team=target_team,
        created_by_agent_id=created_by_agent_id,
        payload=payload,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


async def poll_work_items(
    session: AsyncSession,
    *,
    agent_id: uuid.UUID,
    max_items: int = 10,
) -> list[WorkItem]:
    # Look up agent to know their role/team
    agent_result = await session.execute(select(Agent).where(Agent.id == agent_id))
    agent = agent_result.scalar_one_or_none()
    if agent is None:
        return []

    # Find queued items matching this agent (by direct target, role, or team)
    from sqlalchemy import or_

    stmt = (
        select(WorkItem)
        .where(
            WorkItem.status == "queued",
            or_(
                WorkItem.target_agent_id == agent_id,
                WorkItem.target_role == agent.role,
                WorkItem.target_team == agent.team,
            ),
        )
        .order_by(WorkItem.priority.desc(), WorkItem.created_at.asc())
        .limit(max_items)
        .with_for_update(skip_locked=True)
    )

    result = await session.execute(stmt)
    items = list(result.scalars().all())

    if items:
        now = _utcnow()
        item_ids = [item.id for item in items]
        await session.execute(
            update(WorkItem)
            .where(WorkItem.id.in_(item_ids))
            .values(status="claimed", claimed_by_agent_id=agent_id, claimed_at=now)
        )
        await session.commit()
        # Refresh to get updated state
        for item in items:
            await session.refresh(item)

    return items


async def get_work_item(session: AsyncSession, work_item_id: uuid.UUID) -> WorkItem | None:
    result = await session.execute(select(WorkItem).where(WorkItem.id == work_item_id))
    return result.scalar_one_or_none()


async def ack_work_item(
    session: AsyncSession,
    *,
    work_item_id: uuid.UUID,
    agent_id: uuid.UUID,
    note: str | None = None,
) -> bool:
    result = await session.execute(select(WorkItem).where(WorkItem.id == work_item_id))
    item = result.scalar_one_or_none()
    if item is None:
        return False
    item.status = "acked"
    item.acked_at = _utcnow()
    if note and item.payload is None:
        item.payload = {"ack_note": note}
    elif note:
        item.payload = {**item.payload, "ack_note": note}
    await session.commit()
    return True
