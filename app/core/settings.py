from functools import lru_cache
from typing import Literal

from pydantic import PostgresDsn, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "evalforge"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    log_level: str = "INFO"

    # API
    api_v1_prefix: str = "/api/v1"

    # Database
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "evalforge"
    db_password: str = "evalforge"
    db_name: str = "evalforge"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    @computed_field  # type: ignore[misc]
    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @computed_field  # type: ignore[misc]
    @property
    def sync_database_url(self) -> str:
        """Used by Alembic for migrations (sync driver)."""
        return (
            f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    # Pagination
    default_page_size: int = 20
    max_page_size: int = 100

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.environment == "production":
            if self.debug:
                raise ValueError("debug must be False in production")
            if self.db_password in ("evalforge", "postgres", "password"):
                raise ValueError("Insecure default DB password in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
