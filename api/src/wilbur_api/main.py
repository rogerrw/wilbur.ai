import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from langchain_core.language_models import BaseChatModel

from wilbur_api import health
from wilbur_api.agent.graph import Agent
from wilbur_api.agent.model import create_model
from wilbur_api.auth import routes as auth
from wilbur_api.chats import routes as chats
from wilbur_api.chats.replies import Replies, ReplyInProgress
from wilbur_api.chats.store import ChatNotFound
from wilbur_api.config import Settings
from wilbur_api.databases import Databases
from wilbur_api.http import require_trusted_origin, validation_error_response

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, model: BaseChatModel | None = None) -> FastAPI:
    settings = settings or Settings()
    chat_model = model or create_model(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not settings.allowed_emails:
            logger.warning("ALLOWED_EMAILS is empty, so nobody can register. Set it in .env.")
        databases = Databases(settings)
        replies = Replies(databases, Agent(chat_model, settings.ollama_context))
        app.state.databases = databases
        app.state.replies = replies
        try:
            yield
        finally:
            await replies.stop_all()
            await databases.close()

    app = FastAPI(
        title="Wilbur API", lifespan=lifespan, dependencies=[Depends(require_trusted_origin)]
    )
    app.state.settings = settings
    app.add_exception_handler(RequestValidationError, validation_error_response)
    app.add_exception_handler(ChatNotFound, chats.chat_not_found_response)
    app.add_exception_handler(ReplyInProgress, chats.reply_in_progress_response)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(chats.router)
    return app
