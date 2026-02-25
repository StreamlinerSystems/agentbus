from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://agentbus:agentbus@localhost:5432/agentbus"
    agent_ttl_seconds: int = 60
    host: str = "0.0.0.0"
    port: int = 8000

    model_config = {"env_prefix": "AGENTBUS_"}


settings = Settings()
