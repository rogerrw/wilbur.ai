from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from wilbur_api.config import Settings
from wilbur_api.main import create_app


@asynccontextmanager
async def client_for(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


def unreachable_settings() -> Settings:
    # Nothing listens on port 1, so connections are refused.
    return Settings(
        postgres_port=1,
        postgres_password=SecretStr("pg-secret"),
        mongo_port=1,
        mongo_password=SecretStr("mongo-secret"),
    )


async def test_live_without_databases() -> None:
    async with client_for(unreachable_settings()) as client:
        response = await client.get("/health/live")
    assert response.status_code == 200


async def test_ready_reports_unreachable_databases() -> None:
    async with client_for(unreachable_settings()) as client:
        response = await client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"postgres": "unavailable", "mongo": "unavailable"}


def test_settings_hide_passwords() -> None:
    settings = unreachable_settings()
    shown = f"{settings!r} {settings.postgres_url}"
    assert "pg-secret" not in shown
    assert "mongo-secret" not in shown


@pytest.mark.integration
async def test_ready_with_databases() -> None:
    async with client_for(Settings()) as client:
        response = await client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"postgres": "ok", "mongo": "ok"}


@pytest.mark.integration
async def test_ready_detects_wrong_passwords() -> None:
    settings = Settings(postgres_password=SecretStr("wrong"), mongo_password=SecretStr("wrong"))
    async with client_for(settings) as client:
        response = await client.get("/health/ready")
    assert response.json() == {"postgres": "unavailable", "mongo": "unavailable"}
