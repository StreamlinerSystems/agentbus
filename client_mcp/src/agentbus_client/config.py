from pydantic_settings import BaseSettings


class ClientSettings(BaseSettings):
    hub_url: str = "http://localhost:8000"

    model_config = {"env_prefix": "AGENTBUS_"}


client_settings = ClientSettings()
