import httpx

from agentbus_client.config import client_settings

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(base_url=client_settings.hub_url, timeout=30.0)
    return _client


async def register_agent(name: str, role: str, team: str, capabilities: dict | None = None, meta: dict | None = None) -> dict:
    resp = await _get_client().post(
        "/v1/agents/register",
        json={"name": name, "role": role, "team": team, "capabilities": capabilities, "meta": meta},
    )
    resp.raise_for_status()
    return resp.json()


async def heartbeat_agent(agent_id: str) -> dict:
    resp = await _get_client().post(f"/v1/agents/{agent_id}/heartbeat")
    resp.raise_for_status()
    return resp.json()


async def unregister_agent(agent_id: str) -> dict:
    resp = await _get_client().post(f"/v1/agents/{agent_id}/unregister")
    resp.raise_for_status()
    return resp.json()


async def list_agents(role: str | None = None, team: str | None = None, online_only: bool = True) -> dict:
    params: dict = {"online_only": online_only}
    if role:
        params["role"] = role
    if team:
        params["team"] = team
    resp = await _get_client().get("/v1/agents", params=params)
    resp.raise_for_status()
    return resp.json()


async def list_roles() -> dict:
    resp = await _get_client().get("/v1/agents/roles")
    resp.raise_for_status()
    return resp.json()


async def list_teams() -> dict:
    resp = await _get_client().get("/v1/agents/teams")
    resp.raise_for_status()
    return resp.json()


async def send_work_item(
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
    target = {}
    if target_agent_id:
        target["agent_id"] = target_agent_id
    elif target_role:
        target["role"] = target_role
    elif target_team:
        target["team"] = target_team

    resp = await _get_client().post(
        "/v1/work-items",
        json={
            "kind": kind,
            "title": title,
            "body": body,
            "priority": priority,
            "target": target,
            "created_by_agent_id": created_by_agent_id,
            "payload": payload,
        },
    )
    resp.raise_for_status()
    return resp.json()


async def poll_work_items(agent_id: str, max_items: int = 10) -> dict:
    resp = await _get_client().get("/v1/work-items/poll", params={"agent_id": agent_id, "max_items": max_items})
    resp.raise_for_status()
    return resp.json()


async def ack_work_item(work_item_id: str, agent_id: str, note: str | None = None) -> dict:
    resp = await _get_client().post(
        f"/v1/work-items/{work_item_id}/ack",
        json={"agent_id": agent_id, "note": note},
    )
    resp.raise_for_status()
    return resp.json()
