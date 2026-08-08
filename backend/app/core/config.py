from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILES = (
    PROJECT_ROOT / ".env",
    BACKEND_ROOT / ".env",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(p) for p in ENV_FILES if p.exists()],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "raw-payloads"

    database_url: str = ""

    plaid_client_id: str = ""
    plaid_secret: str = ""
    plaid_env: str = "sandbox"

    # Google AI Studio — use a Flash-Lite model for fast extraction
    google_api_key: str = ""
    gemma_model: str = "gemini-2.5-flash-lite"
    llm_provider: str = "auto"  # auto | google | ollama

    # MCP server (stdio / HTTP at /mcp)
    mcp_tenant_id: str = ""

    # Ollama fallback (local dev when GOOGLE_API_KEY is unset)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma:7b"

    enkrypt_api_key: str = ""
    enkrypt_base_url: str = "https://api.enkryptai.com"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    environment: str = "development"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def cors_origin_regex(self) -> str | None:
        """Allow any Vercel preview/production URL when deployed."""
        if self.environment == "production":
            return r"https://.*\.vercel\.app"
        return None


settings = Settings()
