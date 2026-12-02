from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_SQLITE_URL = f"sqlite:///{(ROOT_DIR / 'backend' / 'watch_builder.db').as_posix()}"


class Settings(BaseSettings):
    app_name: str = "Watch Builder API"
    environment: str = "development"
    app_env: str = "development"
    database_url: str = DEFAULT_SQLITE_URL
    database_backend: str = "database_url"
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "watch_builder"
    mysql_user: str = ""
    mysql_password: str = ""
    admin_api_key: str = ""
    admin_username: str = ""
    admin_password: str = ""
    public_base_url: str = "http://10.0.2.2:8000"
    cors_origins: str = "http://localhost:3000"
    amazon_creators_client_id: str = ""
    amazon_creators_client_secret: str = ""
    amazon_partner_tag: str = ""
    ebay_client_id: str = ""
    ebay_client_secret: str = ""
    aliexpress_app_key: str = ""
    aliexpress_app_secret: str = ""
    aliexpress_tracking_id: str = ""
    aliexpress_target_currency: str = "USD"
    aliexpress_target_language: str = "EN"
    aliexpress_ship_to_country: str = "KR"
    ebay_marketplace_id: str = "EBAY_US"
    ebay_affiliate_campaign_id: str = ""
    ebay_affiliate_reference_id: str = ""
    coupang_partners_access_key: str = ""
    coupang_partners_secret_key: str = ""
    marketplace_cache_hours: int = Field(default=6, ge=1, le=24)
    marketplace_stale_days: int = Field(default=7, ge=1, le=30)
    marketplace_timeout_seconds: float = Field(default=8, ge=1, le=10)
    marketplace_provider_budget_seconds: float = Field(default=10, ge=1, le=30)
    marketplace_queries_per_search: int = Field(default=3, ge=1, le=5)
    marketplace_retry_seconds: int = Field(default=300, ge=30, le=3600)
    offer_stale_hours: int = 24
    max_data_budget_gb: float = 50.0
    media_cache_dir: str = "storage/media"
    raw_staging_dir: str = "storage/staging"
    local_allow_review_media: bool = False
    # Real-data QA is the default even in development. Test/sample fixtures
    # require an explicit debug opt-in.
    include_sample_data: bool = False
    require_publishable_catalog: bool = False

    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", ROOT_DIR / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def sqlalchemy_database_url(self) -> URL:
        if self.database_backend.lower() == "mysql":
            return URL.create(
                "mysql+pymysql",
                username=self.mysql_user,
                password=self.mysql_password,
                host=self.mysql_host,
                port=self.mysql_port,
                database=self.mysql_database,
                query={"charset": "utf8mb4"},
            )
        return make_url(self.database_url)

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.database_backend.lower() not in {"database_url", "mysql"}:
            raise ValueError("DATABASE_BACKEND must be database_url or mysql")
        if self.database_backend.lower() == "mysql" and not self.mysql_user:
            raise ValueError("MYSQL_USER is required when DATABASE_BACKEND=mysql")
        if not self.is_production:
            return self
        errors: list[str] = []
        if not self.public_base_url.lower().startswith("https://"):
            errors.append("PUBLIC_BASE_URL must use HTTPS")
        if self.sqlalchemy_database_url.get_backend_name() != "postgresql":
            errors.append("DATABASE_URL must use PostgreSQL")
        if self.admin_api_key in {"", "change-me-locally"}:
            errors.append("ADMIN_API_KEY must be changed")
        if self.admin_password in {"", "change-me-locally"}:
            errors.append("ADMIN_PASSWORD must be changed")
        if errors:
            raise ValueError("Invalid production configuration: " + "; ".join(errors))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
