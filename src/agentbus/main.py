import logging
import os
import subprocess

from fastapi import FastAPI

from agentbus.api import router
from agentbus.mcp_server import mcp

logger = logging.getLogger(__name__)


def run_migrations():
    """Run alembic migrations via subprocess to avoid async issues."""
    env = os.environ.copy()
    subprocess.run(
        ["python", "-m", "alembic", "upgrade", "head"],
        check=True,
        env=env,
    )


def create_app():
    """Create the combined FastAPI + MCP app."""
    # Run migrations on startup
    try:
        run_migrations()
        logger.info("Database migrations applied")
    except Exception as e:
        logger.warning(f"Migration failed (DB may not be ready yet): {e}")

    # Create the MCP streamable HTTP app as the base (serves /mcp)
    mcp_starlette = mcp.streamable_http_app()

    # Create FastAPI app with REST routes
    api = FastAPI(title="agentbus", version="0.1.0")
    api.include_router(router)

    # Mount FastAPI onto the MCP Starlette app so both coexist
    # MCP handles /mcp, FastAPI handles everything else
    mcp_starlette.mount("/", api)

    return mcp_starlette


app = create_app()


if __name__ == "__main__":
    import uvicorn

    from agentbus.config import settings

    uvicorn.run("agentbus.main:app", host=settings.host, port=settings.port, reload=True)
