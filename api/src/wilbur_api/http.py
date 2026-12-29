"""Request handling shared by every route."""

from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase
from sqlalchemy.ext.asyncio import AsyncSession

from wilbur_api.config import Settings
from wilbur_api.databases import Databases

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """A database session. Routes commit their own changes."""
    databases: Databases = request.app.state.databases
    async with databases.session() as session:
        yield session


def get_mongo(request: Request) -> AsyncDatabase[dict[str, Any]]:
    databases: Databases = request.app.state.databases
    return databases.mongo


SettingsDep = Annotated[Settings, Depends(get_settings)]
DbDep = Annotated[AsyncSession, Depends(get_db)]
MongoDep = Annotated[AsyncDatabase[dict[str, Any]], Depends(get_mongo)]


def require_trusted_origin(request: Request, settings: SettingsDep) -> None:
    """Block other websites from making changes with a signed-in user's cookie."""
    if request.method in SAFE_METHODS:
        return
    if request.headers.get("origin") not in settings.allowed_origins:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Untrusted origin")


def validation_error_response(_: Request, error: Exception) -> JSONResponse:
    """Describe invalid fields without repeating their values, which may be private."""
    assert isinstance(error, RequestValidationError)  # noqa: S101
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)
