from collections.abc import AsyncIterator, Sequence
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, ConfigDict, StringConstraints

from wilbur_api.auth.sessions import CurrentUser
from wilbur_api.chats import store
from wilbur_api.chats.replies import Delta, Done, Failed, Replies, Reply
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
    # True for a reply that was cut short. Messages saved before this existed don't have it.
    incomplete: bool = False


class NewMessage(BaseModel):
    # Postgres can't store NUL characters, and the first message becomes the chat's title.
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=4000, pattern=r"^[^\x00]*$"
        ),
    ]


class ChatWithMessages(ChatOut):
    messages: list[MessageOut]


def chat_not_found_response(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Chat not found"}, status_code=status.HTTP_404_NOT_FOUND)


def reply_in_progress_response(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(
        {"detail": "Wilbur is still replying in this chat"}, status_code=status.HTTP_409_CONFLICT
    )


def get_replies(request: Request) -> Replies:
    replies: Replies = request.app.state.replies
    return replies


RepliesDep = Annotated[Replies, Depends(get_replies)]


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
async def delete_chat(
    chat_id: UUID, user: CurrentUser, db: DbDep, mongo: MongoDep, replies: RepliesDep
) -> None:
    await store.delete_chat(db, mongo, user_id=user.id, chat_id=chat_id)
    # A reply in progress can no longer be saved, so there is nothing left to clean up.
    await replies.stop(chat_id)


async def start_reply(
    chat_id: UUID,
    body: NewMessage,
    user: CurrentUser,
    db: DbDep,
    mongo: MongoDep,
    replies: RepliesDep,
    response: Response,
) -> AsyncIterator[Reply]:
    """Save the user's message and start the reply. Errors here come before the stream."""
    # Stops proxies such as Next.js from compressing the stream, which would hold it back.
    response.headers["Cache-Control"] = "no-transform"
    # Check the owner first, so that a stranger can't tell that a reply is in progress.
    await store.get_chat(db, user_id=user.id, chat_id=chat_id)
    reply = replies.begin(user_id=user.id, chat_id=chat_id)
    try:
        await store.add_message(
            db, mongo, user_id=user.id, chat_id=chat_id, role="user", text=body.text
        )
        # Saved messages are redacted, so the model never sees the original text.
        _, messages = await store.open_chat(db, mongo, user_id=user.id, chat_id=chat_id)
        # FastAPI closes the session only after the stream ends. Release its connection now.
        await db.close()
        reply.start(messages)
        yield reply
    finally:
        # Runs when the stream ends, including when the browser disconnects.
        await reply.stop()


@router.post("/{chat_id}/messages", response_class=EventSourceResponse)
async def send_message(
    reply: Annotated[Reply, Depends(start_reply)],
) -> AsyncIterator[ServerSentEvent]:
    """Send a message and stream the reply as `delta` events, then `done` or `error`."""
    async for event in reply.events():
        name, data = _describe(event)
        yield ServerSentEvent(event=name, data=data)


def _describe(event: Delta | Done | Failed) -> tuple[str, dict[str, Any]]:
    match event:
        case Delta(text):
            return "delta", {"text": text}
        case Done(message):
            return "done", {"message": MessageOut.model_validate(message)}
        case Failed(detail):
            return "error", {"detail": detail}
