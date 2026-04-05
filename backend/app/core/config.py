from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://copilot:copilot@localhost:5432/copilot"
    anthropic_api_key: str = ""
    anthropic_base_url: str = ""
    github_token: str = ""
    memex_mcp_url: str = "http://localhost:8001"
    llm_providers_file: str = "providers.local.json"
    llm_default_provider: str = "api-proxy-google"
    cors_origins: str = (
        "http://localhost:3000,"
        "http://localhost:3001,"
        "http://127.0.0.1:3000,"
        "http://127.0.0.1:3001"
    )
    embedding_provider: str = "openai"
    embedding_provider_name: str = "api-proxy-embedding"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_fallback_provider: str = "local_hashing"
    copilot_k8s_namespace: str = "investment-copilot-demo"
    copilot_backend_health_url: str = "http://backend:8000/health"
    demo_api_key: str = ""  # if empty, auth is disabled (local dev)

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
