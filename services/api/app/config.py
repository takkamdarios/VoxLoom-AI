from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "VoxLoom AI"
    app_version: str = "0.2.0"
    # Bump when the HTTP contract changes in a way the web app must know about
    # (keep in sync with apps/web/src/lib/api-contract.ts).
    api_contract_version: str = "2026-12-20-ayrshare"
    # Read from APP_BUILD_REVISION; empty means "resolve from git at runtime".
    app_build_revision: str = ""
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

    # Public origins used for Ayrshare Link Session origin/redirect (never localhost in production UI copy).
    voxloom_public_origin: str = ""
    # Alias preferred by operators; falls back to public_api_url when empty.
    voxloom_public_api_url: str = ""

    # Legacy native OAuth callback overrides (kept for migration of old installs; social Connect uses Ayrshare).
    tiktok_redirect_uri: str = ""
    meta_redirect_uri: str = ""
    instagram_redirect_uri: str = ""
    google_redirect_uri: str = ""

    # Ayrshare — centralized production social provider (operator-managed).
    # Social Connect is available when AYRSHARE_API_KEY is set. No automatic purchases.
    ayrshare_enabled: bool = True
    ayrshare_api_key: str = ""
    # grid (default hosted linking) | connect (requires Max Pack; falls back to grid on code 504)
    ayrshare_link_mode: str = "grid"
    ayrshare_api_base: str = "https://api.ayrshare.com/api"
    # Deprecated JWT fields (ignored by Link Sessions path; retained so old .env files still load).
    ayrshare_private_key: str = ""
    ayrshare_domain: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
