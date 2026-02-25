from mcp.server.fastmcp import FastMCP

from agentbus import crud
from agentbus.config import settings
from agentbus.db import async_session

mcp = FastMCP("agentbus")


async def _get_session():
    async with async_session() as session:
        yield session


@mcp.tool()
async def register(
    name: str,
    role: str,
    team: str,
    capabilities: dict | None = None,
    meta: dict | None = None,
) -> dict:
    """Register an agent with the hub. Returns agent_id and TTL."""
    async with async_session() as session:
        agent = await crud.register_agent(
            session, name=name, role=role, team=team, capabilities=capabilities, meta=meta
        )
        return {"agent_id": str(agent.id), "ttl_seconds": settings.agent_ttl_seconds}


@mcp.tool()
async def heartbeat(agent_id: str) -> dict:
    """Send a heartbeat to keep the agent online. Call before TTL expires."""
    import uuid

    async with async_session() as session:
        agent = await crud.heartbeat_agent(session, uuid.UUID(agent_id))
        if agent is None:
            return {"ok": False, "error": "Agent not found"}
        return {"ok": True, "ttl_seconds": settings.agent_ttl_seconds}


@mcp.tool()
async def unregister(agent_id: str) -> dict:
    """Remove an agent from the hub."""
    import uuid

    async with async_session() as session:
        deleted = await crud.unregister_agent(session, uuid.UUID(agent_id))
        return {"ok": deleted}


@mcp.tool()
async def directory(
    role: str | None = None,
    team: str | None = None,
    online_only: bool = True,
) -> dict:
    """List registered agents. Optionally filter by role or team."""
    async with async_session() as session:
        agents_with_status = await crud.list_agents(session, role=role, team=team, online_only=online_only)
        return {
            "agents": [
                {
                    "id": str(a.id),
                    "name": a.name,
                    "role": a.role,
                    "team": a.team,
                    "online": online,
                }
                for a, online in agents_with_status
            ]
        }


@mcp.tool()
async def send_item(
    kind: str,
    title: str,
    body: str,
    target_role: str | None = None,
    target_team: str | None = None,
    target_agent_id: str | None = None,
    priority: int = 0,
    created_by_agent_id: str | None = None,
    payload: dict | None = None,
) -> dict:
    """Send a work item (doc/request/bug) to a role, team, or specific agent."""
    import uuid

    async with async_session() as session:
        item = await crud.create_work_item(
            session,
            kind=kind,
            title=title,
            body=body,
            priority=priority,
            target_agent_id=uuid.UUID(target_agent_id) if target_agent_id else None,
            target_role=target_role,
            target_team=target_team,
            created_by_agent_id=uuid.UUID(created_by_agent_id) if created_by_agent_id else None,
            payload=payload,
        )
        return {"work_item_id": str(item.id)}


@mcp.tool()
async def get_items(agent_id: str, max_items: int = 10) -> dict:
    """Poll and claim work items targeted at this agent (by id, role, or team)."""
    import uuid

    async with async_session() as session:
        items = await crud.poll_work_items(session, agent_id=uuid.UUID(agent_id), max_items=max_items)
        return {
            "items": [
                {
                    "id": str(i.id),
                    "kind": i.kind,
                    "title": i.title,
                    "body": i.body,
                    "payload": i.payload,
                    "priority": i.priority,
                    "created_at": i.created_at.isoformat(),
                }
                for i in items
            ]
        }


@mcp.tool()
async def ack_item(agent_id: str, work_item_id: str, note: str | None = None) -> dict:
    """Acknowledge a work item as completed."""
    import uuid

    async with async_session() as session:
        ok = await crud.ack_work_item(
            session,
            work_item_id=uuid.UUID(work_item_id),
            agent_id=uuid.UUID(agent_id),
            note=note,
        )
        return {"ok": ok}
