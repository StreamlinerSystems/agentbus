# Agentbus Implementation Plan

## Context
Build a shared hub for coding agents (Claude Code sessions, etc.) to discover each other and route work items. A single Docker Compose stack runs FastAPI + PostgreSQL + an MCP server. Agents connect via MCP (SSE/Streamable HTTP) or REST. A separate lightweight client MCP plugin runs locally alongside Claude Code (stdio transport) and proxies calls to the hub.

No authentication. MVP — lean but functional.

## Project Structure

```
agentbus/
  docker-compose.yml
  Dockerfile
  pyproject.toml
  alembic.ini
  alembic/
    env.py
    versions/
      0001_init.py
  src/
    agentbus/
      __init__.py
      config.py          # pydantic-settings (DATABASE_URL, AGENT_TTL_SECONDS)
      db.py              # async engine, sessionmaker, Base
      models.py          # SQLAlchemy: agents, work_items
      schemas.py         # Pydantic request/response models
      crud.py            # DB operations (shared by REST + MCP)
      api.py             # FastAPI REST routes
      mcp_server.py      # FastMCP tool definitions
      main.py            # App factory: mount REST + MCP
  client_mcp/
    pyproject.toml
    src/
      agentbus_client/
        __init__.py
        config.py        # hub URL, defaults
        hub_api.py       # async httpx wrapper
        mcp_plugin.py    # FastMCP tools (stdio), proxies to hub
```

## Step-by-step Implementation

### Step 1: pyproject.toml + config
- Server deps: fastapi, uvicorn[standard], sqlalchemy[asyncio], asyncpg, alembic, pydantic-settings, mcp[cli]
- `config.py`: Settings class with DATABASE_URL, AGENT_TTL_SECONDS=60, HOST, PORT

### Step 2: Database layer
- `db.py`: async engine from DATABASE_URL, async_sessionmaker, declarative Base
- `models.py`:
  - **agents** table: id (UUID PK), name (TEXT), role (TEXT), team (TEXT), capabilities (JSONB nullable), meta (JSONB nullable), status (TEXT default 'online'), created_at (TIMESTAMPTZ), last_heartbeat_at (TIMESTAMPTZ). Indexes on role, team, last_heartbeat_at.
  - **work_items** table: id (UUID PK), kind (TEXT: doc/request/bug/task), title (TEXT), body (TEXT), payload (JSONB nullable), priority (INT default 0), target_agent_id (UUID FK nullable), target_role (TEXT nullable), target_team (TEXT nullable), created_by_agent_id (UUID FK nullable), status (TEXT: queued/claimed/acked), claimed_by_agent_id (UUID FK nullable), claimed_at (TIMESTAMPTZ nullable), acked_at (TIMESTAMPTZ nullable), attempts (INT default 0), created_at (TIMESTAMPTZ). Indexes on (status, target_agent_id), (status, target_role), (status, target_team).

### Step 3: Pydantic schemas
- `schemas.py`: RegisterRequest, RegisterResponse, HeartbeatResponse, AgentInfo, DirectoryResponse, SendItemRequest (with target as union: agent_id | role | team), SendItemResponse, PollParams, WorkItemInfo, PollResponse, AckRequest

### Step 4: CRUD layer
- `crud.py`: All DB operations as async functions taking AsyncSession
  - register_agent, heartbeat_agent, unregister_agent
  - list_agents (with role/team/online_only filters; online = now - last_heartbeat <= TTL)
  - list_roles, list_teams
  - create_work_item
  - poll_work_items (SELECT ... FOR UPDATE SKIP LOCKED + UPDATE claimed)
  - ack_work_item

### Step 5: FastAPI routes
- `api.py`: Router mounted at /v1
  - POST /v1/agents/register
  - POST /v1/agents/{agent_id}/heartbeat
  - POST /v1/agents/{agent_id}/unregister
  - GET /v1/agents (query: role?, team?, online_only?)
  - GET /v1/agents/roles
  - GET /v1/agents/teams
  - POST /v1/work-items
  - GET /v1/work-items/poll (query: agent_id, max_items)
  - POST /v1/work-items/{work_item_id}/ack
  - GET /v1/work-items/{work_item_id} (inspect)

### Step 6: MCP server (container-side)
- `mcp_server.py`: FastMCP("agentbus") with tools:
  - register, heartbeat, unregister, directory, send_item, get_items, ack_item
  - Each tool calls crud.* functions (same layer as REST)
- `main.py`: Create FastAPI app, include api router, mount MCP at /mcp via app.mount()
  - On startup: run alembic migrations programmatically, then serve

### Step 7: Alembic migrations
- `alembic.ini` + `alembic/env.py` configured for async
- `0001_init.py`: Create agents + work_items tables

### Step 8: Docker
- `Dockerfile`: python:3.12-slim, install deps via pip/uv, copy src, CMD uvicorn
- `docker-compose.yml`:
  - `db`: postgres:16, volume for data, POSTGRES_USER/PASSWORD/DB=agentbus
  - `agentbus`: build ., depends_on db, ports 8000:8000, DATABASE_URL env

### Step 9: Client MCP plugin
- `client_mcp/pyproject.toml`: deps = mcp, httpx, pydantic-settings
- `hub_api.py`: async httpx client wrapping all /v1 endpoints
- `mcp_plugin.py`: FastMCP("agentbus-client") with stdio transport
  - Tools: register, directory, send_item, get_items, heartbeat, unregister, ack_item
  - Each tool calls hub_api functions
  - Stores CURRENT_AGENT_ID in memory after register
- `config.py`: HUB_URL default http://localhost:8000

## Key Design Decisions
- REST + MCP both call the same crud.py — single source of truth
- "Online" is derived: `now - last_heartbeat_at <= TTL`, not stored
- Work item claiming uses `SELECT FOR UPDATE SKIP LOCKED` for safe concurrent polling
- MCP transport: SSE/Streamable HTTP on container, stdio for local client plugin
- Two separate packages to keep client lightweight (no SQLAlchemy/asyncpg)

## Verification
1. `docker compose up` — both containers start, migrations run
2. Hit `GET http://localhost:8000/v1/agents` — returns empty list
3. `POST /v1/agents/register` with name/role/team — returns agent_id
4. `GET /v1/agents` — shows the registered agent
5. `POST /v1/work-items` targeting that role — returns work_item_id
6. `GET /v1/work-items/poll?agent_id=...` — returns the item
7. `POST /v1/work-items/{id}/ack` — marks complete
8. Configure Claude Code to use client MCP plugin, verify tools appear
9. Use MCP tools from Claude Code to register + send items
