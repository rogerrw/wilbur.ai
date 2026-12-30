"""Run the API for browser tests, using databases that are deleted afterwards."""

import asyncio
import signal
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import uvicorn
from alembic import command
from alembic.config import Config
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGenerationChunk
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from tests.fake_model import FakeModel
from wilbur_api.config import Settings
from wilbur_api.databases import Databases
from wilbur_api.main import create_app

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
DATABASE = "wilbur_e2e"
API_PORT = 8011
WEB_ORIGIN = "http://localhost:3011"
EMAIL_COUNT = 20


class ScriptedModel(FakeModel):
    """Writes slowly enough to watch, and fails if the message says "fail"."""

    async def _astream(
        self, messages: list[BaseMessage], *args: Any, **kwargs: Any
    ) -> AsyncIterator[ChatGenerationChunk]:
        self.pieces = ["Where are you ", "flying ", "from?"]
        self.error = RuntimeError("asked to fail") if "fail" in messages[-1].text else None
        async for chunk in super()._astream(messages, *args, **kwargs):
            yield chunk
            await asyncio.sleep(0.5)


async def drop_databases(settings: Settings, *, recreate: bool) -> None:
    databases = Databases(settings)
    await databases.mongo_client.drop_database(DATABASE)
    await databases.close()
    admin = create_async_engine(
        Settings().postgres_url, isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    async with admin.connect() as connection:
        await connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)"))
        if recreate:
            await connection.execute(text(f"CREATE DATABASE {DATABASE}"))
    await admin.dispose()


async def migrate(settings: Settings) -> None:
    engine = create_async_engine(settings.postgres_url, poolclass=NullPool)
    config = Config(ALEMBIC_INI)
    async with engine.begin() as connection:
        config.attributes["connection"] = connection.sync_connection
        await connection.run_sync(lambda _: command.upgrade(config, "head"))
    await engine.dispose()


def main() -> None:
    # Exit normally when stopped, so that the cleanup below runs.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    settings = Settings(
        postgres_db=DATABASE,
        mongo_db=DATABASE,
        allowed_emails=frozenset(f"e2e-{n}@example.com" for n in range(EMAIL_COUNT)),
        allowed_origins=frozenset({WEB_ORIGIN}),
    )
    asyncio.run(drop_databases(settings, recreate=True))
    try:
        asyncio.run(migrate(settings))
        uvicorn.run(create_app(settings, ScriptedModel()), port=API_PORT, log_level="warning")
    finally:
        asyncio.run(drop_databases(settings, recreate=False))


if __name__ == "__main__":
    main()
