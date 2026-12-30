"""Chats live in Postgres and their messages in MongoDB, under the same chat ID.

Postgres decides who owns a chat, so every function checks there first.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from wilbur_api.chats.redaction import redact
from wilbur_api.models import Chat

Mongo = AsyncDatabase[dict[str, Any]]
Role = Literal["user", "assistant"]

MESSAGES = "messages"
TITLE_LENGTH = 60
# IDs break ties between messages saved in the same millisecond.
_MESSAGE_ORDER = [("created_at", ASCENDING), ("_id", ASCENDING)]


class ChatNotFound(LookupError):
    """The chat does not exist or belongs to someone else."""


async def get_chat(
    db: AsyncSession, *, user_id: UUID, chat_id: UUID, for_update: bool = False
) -> Chat:
    query = select(Chat).where(Chat.id == chat_id, Chat.user_id == user_id)
    chat = await db.scalar(query.with_for_update() if for_update else query)
    if chat is None:
        raise ChatNotFound
    return chat


async def create_chat(db: AsyncSession, *, user_id: UUID) -> Chat:
    chat = Chat(user_id=user_id)
    db.add(chat)
    await db.commit()
    return chat


async def list_chats(db: AsyncSession, *, user_id: UUID) -> Sequence[Chat]:
    query = select(Chat).where(Chat.user_id == user_id).order_by(Chat.updated_at.desc(), Chat.id)
    return (await db.scalars(query)).all()


async def open_chat(
    db: AsyncSession, mongo: Mongo, *, user_id: UUID, chat_id: UUID
) -> tuple[Chat, list[dict[str, Any]]]:
    chat = await get_chat(db, user_id=user_id, chat_id=chat_id)
    messages = await mongo[MESSAGES].find({"chat_id": chat_id}).sort(_MESSAGE_ORDER).to_list()
    return chat, messages


def _title_from(text: str) -> str:
    title = " ".join(text.split())
    return title if len(title) <= TITLE_LENGTH else title[: TITLE_LENGTH - 1].rstrip() + "…"


async def add_message(
    db: AsyncSession,
    mongo: Mongo,
    *,
    user_id: UUID,
    chat_id: UUID,
    role: Role,
    text: str,
    incomplete: bool = False,
) -> dict[str, Any]:
    """Save a message and return it. A reply that was cut short is marked incomplete."""
    # The row lock stops a delete from finishing midway and leaving this message behind.
    chat = await get_chat(db, user_id=user_id, chat_id=chat_id, for_update=True)
    text = redact(text)
    if chat.title is None and role == "user":
        chat.title = _title_from(text) or None
        # Does nothing if the index already exists.
        await mongo[MESSAGES].create_index([("chat_id", ASCENDING), *_MESSAGE_ORDER])
    chat.updated_at = func.now()
    now = datetime.now(UTC)
    message = {
        "chat_id": chat_id,
        "role": role,
        "parts": [{"type": "text", "text": text}],
        # MongoDB keeps milliseconds, so return the same time that will be read back.
        "created_at": now.replace(microsecond=now.microsecond // 1000 * 1000),
        "incomplete": incomplete,
    }
    await mongo[MESSAGES].insert_one(message)
    await db.commit()
    return message


async def delete_chat(db: AsyncSession, mongo: Mongo, *, user_id: UUID, chat_id: UUID) -> None:
    chat = await get_chat(db, user_id=user_id, chat_id=chat_id, for_update=True)
    # Messages go first. If this fails, the chat is still listed and can be deleted again.
    await mongo[MESSAGES].delete_many({"chat_id": chat_id})
    await db.delete(chat)
    await db.commit()
