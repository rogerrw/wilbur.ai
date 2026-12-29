from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from wilbur_api import health
from wilbur_api.config import Settings
from wilbur_api.databases import Databases


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.databases = Databases(settings or Settings())
        try:
            yield
        finally:
            await app.state.databases.close()

    app = FastAPI(title="Wilbur API", lifespan=lifespan)
    app.include_router(health.router)
    return app
