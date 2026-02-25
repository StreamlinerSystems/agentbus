import asyncio
import logging

from alembic import command
from alembic.config import Config
from fastapi import FastAPI

from agentbus.api import router
from agentbus.mcp_server import mcp

logger = logging.getLogger(__name__)


def run_migrations():
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")


def create_app() -> FastAPI:
    """Create the combined FastAPI + MCP app."""
    # Run migrations on startup
    try:
        run_migrations()
        logger.info("Database migrations applied")
    except Exception as e:
        logger.warning(f"Migration failed (DB may not be ready yet): {e}")

    # Create the MCP streamable HTTP app as the base
    # Use stateless_http=True to avoid session management complexity
    mcp_starlette = mcp.streamable_http_app(path="/mcp")

    # Create FastAPI app
    api = FastAPI(title="agentbus", version="0.1.0")
    api.include_router(router)

    # Mount FastAPI onto the MCP Starlette app so both coexist
    mcp_starlette.mount("/", api)

    return mcp_starlette


app = create_app()


if __name__ == "__main__":
    import uvicorn

    from agentbus.config import settings

    uvicorn.run("agentbus.main:app", host=settings.host, port=settings.port, reload=True)
