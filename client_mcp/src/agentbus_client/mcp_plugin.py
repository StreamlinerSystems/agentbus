import json

from mcp.server.fastmcp import FastMCP

from agentbus_client import hub_api

mcp = FastMCP("agentbus-client")

# In-memory state for current session
_current_agent_id: str | None = None


@mcp.tool()
async def register(name: str, role: str, team: str, capabilities: dict | None = None, meta: dict | None = None) -> str:
    """Register this agent session with the agentbus hub. Returns your agent_id."""
    global _current_agent_id
    result = await hub_api.register_agent(name=name, role=role, team=team, capabilities=capabilities, meta=meta)
    _current_agent_id = result["agent_id"]
    return json.dumps(result)


@mcp.tool()
async def heartbeat() -> str:
    """Send a heartbeat to stay online. Must be called before TTL expires."""
    if _current_agent_id is None:
        return json.dumps({"error": "Not registered. Call register first."})
    result = await hub_api.heartbeat_agent(_current_agent_id)
    return json.dumps(result)


@mcp.tool()
async def unregister() -> str:
    """Unregister this agent from the hub."""
    global _current_agent_id
    if _current_agent_id is None:
        return json.dumps({"error": "Not registered."})
    result = await hub_api.unregister_agent(_current_agent_id)
    _current_agent_id = None
    return json.dumps(result)


@mcp.tool()
async def directory(role: str | None = None, team: str | None = None, online_only: bool = True) -> str:
    """List agents registered on the hub. Filter by role or team."""
    result = await hub_api.list_agents(role=role, team=team, online_only=online_only)
    return json.dumps(result)


@mcp.tool()
async def roles() -> str:
    """List all active roles on the hub."""
    result = await hub_api.list_roles()
    return json.dumps(result)


@mcp.tool()
async def teams() -> str:
    """List all active teams on the hub."""
    result = await hub_api.list_teams()
    return json.dumps(result)


@mcp.tool()
async def send_item(
    kind: str,
    title: str,
    body: str,
    target_role: str | None = None,
    target_team: str | None = None,
    target_agent_id: str | None = None,
    priority: int = 0,
    payload: dict | None = None,
) -> str:
    """Send a work item (doc/request/bug) to a role, team, or specific agent."""
    result = await hub_api.send_work_item(
        kind=kind,
        title=title,
        body=body,
        target_role=target_role,
        target_team=target_team,
        target_agent_id=target_agent_id,
        priority=priority,
        created_by_agent_id=_current_agent_id,
        payload=payload,
    )
    return json.dumps(result)


@mcp.tool()
async def get_items(max_items: int = 10) -> str:
    """Poll and claim work items targeted at this agent (by id, role, or team)."""
    if _current_agent_id is None:
        return json.dumps({"error": "Not registered. Call register first."})
    result = await hub_api.poll_work_items(_current_agent_id, max_items=max_items)
    return json.dumps(result)


@mcp.tool()
async def ack_item(work_item_id: str, note: str | None = None) -> str:
    """Acknowledge a work item as completed."""
    if _current_agent_id is None:
        return json.dumps({"error": "Not registered. Call register first."})
    result = await hub_api.ack_work_item(work_item_id=work_item_id, agent_id=_current_agent_id, note=note)
    return json.dumps(result)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
