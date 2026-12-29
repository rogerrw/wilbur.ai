from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError

from wilbur_api import health
from wilbur_api.auth import routes as auth
from wilbur_api.chats import routes as chats
from wilbur_api.chats.store import ChatNotFound
from wilbur_api.config import Settings
from wilbur_api.databases import Databases
from wilbur_api.http import require_trusted_origin, validation_error_response


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.databases = Databases(settings)
        try:
            yield
        finally:
            await app.state.databases.close()

    app = FastAPI(
        title="Wilbur API", lifespan=lifespan, dependencies=[Depends(require_trusted_origin)]
    )
    app.state.settings = settings
    app.add_exception_handler(RequestValidationError, validation_error_response)
    app.add_exception_handler(ChatNotFound, chats.chat_not_found_response)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(chats.router)
    return app
