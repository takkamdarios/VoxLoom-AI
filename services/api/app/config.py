from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "VoxLoom AI"
    public_web_url: str = "http://localhost:3010"
    public_api_url: str = "http://localhost:8010"
    cors_origins: str = "http://localhost:3010"

    auth_secret: str = "dev-only-change-me-use-openssl-rand-hex-32"
    access_token_expire_minutes: int = 60
    session_cookie_name: str = "voxloom_session"
    session_secure: bool = False

    database_url: str = "postgresql+psycopg://voxloom:voxloom@localhost:5433/voxloom"
    redis_url: str = "redis://localhost:6380/0"

    demo_workspace_enabled: bool = False
    external_writes_enabled: bool = False
    default_timezone: str = "Europe/Brussels"

    # OAuth callback overrides (else PUBLIC_API_URL + /connections/oauth/{provider}/callback).
    tiktok_redirect_uri: str = ""
    meta_redirect_uri: str = ""
    google_redirect_uri: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
