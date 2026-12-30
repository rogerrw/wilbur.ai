from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from tests.fake_model import FakeModel
from wilbur_api.config import Settings
from wilbur_api.databases import Databases
from wilbur_api.main import create_app

ORIGIN = "https://wilbur.example"
EMAIL = "traveler@example.com"
OTHER_EMAIL = "friend@example.com"
PASSWORD = "correct horse battery"

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def alembic_config(connection: Connection) -> Config:
    config = Config(ALEMBIC_INI)
    config.attributes["connection"] = connection
    return config


@pytest.fixture
async def empty_database() -> AsyncIterator[AsyncEngine]:
    """A temporary Postgres database, separate from the development one."""
    url = Settings().postgres_url
    name = f"wilbur_test_{uuid4().hex}"
    admin = create_async_engine(url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    async with admin.connect() as connection:
        await connection.execute(text(f"CREATE DATABASE {name}"))
    engine = create_async_engine(url.set(database=name), poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()
        async with admin.connect() as connection:
            await connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        await admin.dispose()


@pytest.fixture
async def database(empty_database: AsyncEngine) -> AsyncEngine:
    async with empty_database.begin() as connection:
        await connection.run_sync(lambda sync: command.upgrade(alembic_config(sync), "head"))
    return empty_database


@pytest.fixture
async def session(database: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(database, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
async def app(database: AsyncEngine, model: FakeModel) -> AsyncIterator[FastAPI]:
    """The app, using temporary databases with the same name in Postgres and MongoDB."""
    name = database.url.database or ""
    assert name.startswith("wilbur_test_")
    app = create_app(
        Settings(
            postgres_db=name,
            mongo_db=name,
            allowed_emails=frozenset({EMAIL, OTHER_EMAIL}),
            allowed_origins=frozenset({ORIGIN}),
            cookie_secure=True,
        ),
        model,
    )
    async with app.router.lifespan_context(app):
        databases: Databases = app.state.databases
        try:
            yield app
        finally:
            await databases.mongo_client.drop_database(name)


def browser(app: FastAPI) -> AsyncClient:
    """A client with its own cookies."""
    return AsyncClient(
        transport=ASGITransport(app=app), base_url=ORIGIN, headers={"Origin": ORIGIN}
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with browser(app) as client:
        yield client


async def sign_up(client: AsyncClient, email: str) -> UUID:
    response = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201
    return UUID(response.json()["id"])


@pytest.fixture
async def user_id(client: AsyncClient) -> UUID:
    """Signs `client` in."""
    return await sign_up(client, EMAIL)


@pytest.fixture
async def stranger(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A second signed-in user."""
    async with browser(app) as client:
        await sign_up(client, OTHER_EMAIL)
        yield client


@pytest.fixture
def databases(app: FastAPI) -> Databases:
    databases: Databases = app.state.databases
    return databases


async def new_chat(client: AsyncClient) -> str:
    response = await client.post("/chats")
    assert response.status_code == 201
    chat_id: str = response.json()["id"]
    return chat_id


async def open_chat(client: AsyncClient, chat_id: str) -> dict[str, Any]:
    response = await client.get(f"/chats/{chat_id}")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body
