from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL

CommaSeparated = Annotated[frozenset[str], NoDecode]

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

    allowed_emails: CommaSeparated = frozenset()
    allowed_origins: CommaSeparated = frozenset({"http://localhost:3010", "http://localhost:8010"})
    cookie_secure: bool = True

    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3.5:9b"
    # In tokens. The instructions and the longest reply need about 3,000 of them.
    ollama_context: int = Field(default=8192, ge=4096)

    @field_validator("allowed_emails", "allowed_origins", mode="before")
    @classmethod
    def split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return {item.strip().lower() for item in value.split(",") if item.strip()}
        return value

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
