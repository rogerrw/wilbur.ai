from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Settings from the environment, falling back to the repo's .env file."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5434
    postgres_user: str = "wilbur"
    postgres_password: SecretStr = Field(min_length=1)
    postgres_db: str = "wilbur"

    mongo_host: str = "127.0.0.1"
    mongo_port: int = 27018
    mongo_user: str = "wilbur"
    mongo_password: SecretStr = Field(min_length=1)
    mongo_db: str = "wilbur"

    @property
    def postgres_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def mongo_options(self) -> dict[str, Any]:
        return {
            "host": self.mongo_host,
            "port": self.mongo_port,
            "username": self.mongo_user,
            "password": self.mongo_password.get_secret_value(),
        }
