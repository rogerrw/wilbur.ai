from typing import Any

from pymongo import AsyncMongoClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from wilbur_api.config import Settings


class Databases:
    """Holds the shared Postgres and MongoDB connection pools."""

    def __init__(self, settings: Settings) -> None:
        self.postgres = create_async_engine(
            settings.postgres_url, pool_pre_ping=True, connect_args={"timeout": 5}
        )
        self.session = async_sessionmaker(self.postgres, expire_on_commit=False)
        self.mongo_client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
            **settings.mongo_options,
            serverSelectionTimeoutMS=3000,
            tz_aware=True,
            uuidRepresentation="standard",
        )
        self.mongo = self.mongo_client[settings.mongo_db]

    async def ping_postgres(self) -> None:
        async with self.postgres.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def ping_mongo(self) -> None:
        # Unlike "ping", this command fails if the credentials are wrong.
        await self.mongo.list_collection_names()

    async def close(self) -> None:
        await self.postgres.dispose()
        await self.mongo_client.close()
