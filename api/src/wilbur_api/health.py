import asyncio
import logging
from collections.abc import Awaitable
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from wilbur_api.databases import Databases

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["health"])

CHECK_TIMEOUT_SECONDS = 5
CheckStatus = Literal["ok", "unavailable"]


class Readiness(BaseModel):
    postgres: CheckStatus
    mongo: CheckStatus


async def _check(name: str, ping: Awaitable[None]) -> CheckStatus:
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            await ping
    except Exception as error:
        # Log only the type: driver messages can include connection details.
        logger.warning("Health check failed for %s: %s", name, type(error).__name__)
        return "unavailable"
    return "ok"


@router.get("/live")
async def live() -> dict[str, str]:
    """The process is running."""
    return {"status": "ok"}


@router.get("/ready", responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Readiness}})
async def ready(request: Request, response: Response) -> Readiness:
    """The process can reach both databases."""
    databases: Databases = request.app.state.databases
    postgres, mongo = await asyncio.gather(
        _check("postgres", databases.ping_postgres()),
        _check("mongo", databases.ping_mongo()),
    )
    if "unavailable" in (postgres, mongo):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Readiness(postgres=postgres, mongo=mongo)
