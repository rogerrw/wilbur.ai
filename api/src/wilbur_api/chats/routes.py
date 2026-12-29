from collections.abc import Sequence
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from wilbur_api.auth.sessions import CurrentUser
from wilbur_api.chats import store
from wilbur_api.http import DbDep, MongoDep
from wilbur_api.models import Chat

router = APIRouter(prefix="/chats", tags=["chats"])


class ChatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class TextPart(BaseModel):
    type: Literal["text"]
    text: str


class MessageOut(BaseModel):
    role: store.Role
    parts: list[TextPart]
    created_at: datetime


class ChatWithMessages(ChatOut):
    messages: list[MessageOut]


def chat_not_found_response(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Chat not found"}, status_code=status.HTTP_404_NOT_FOUND)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ChatOut)
async def create_chat(user: CurrentUser, db: DbDep) -> Chat:
    return await store.create_chat(db, user_id=user.id)


@router.get("", response_model=list[ChatOut])
async def list_chats(user: CurrentUser, db: DbDep) -> Sequence[Chat]:
    """Your chats, most recently active first."""
    return await store.list_chats(db, user_id=user.id)


@router.get("/{chat_id}")
async def open_chat(
    chat_id: UUID, user: CurrentUser, db: DbDep, mongo: MongoDep
) -> ChatWithMessages:
    chat, messages = await store.open_chat(db, mongo, user_id=user.id, chat_id=chat_id)
    return ChatWithMessages(
        **ChatOut.model_validate(chat).model_dump(),
        messages=[MessageOut.model_validate(message) for message in messages],
    )


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(chat_id: UUID, user: CurrentUser, db: DbDep, mongo: MongoDep) -> None:
    await store.delete_chat(db, mongo, user_id=user.id, chat_id=chat_id)
