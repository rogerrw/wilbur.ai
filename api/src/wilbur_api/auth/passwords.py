import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
# Checked when an email is unknown, so that both cases take a similar time.
_UNKNOWN_USER_HASH = _hasher.hash("no account has this password")
# Each hash uses 64 MiB of memory, so limit how many run at once.
_slots = asyncio.Semaphore(4)


async def hash_password(password: str) -> str:
    async with _slots:
        return await asyncio.to_thread(_hasher.hash, password)


def _verify(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


async def verify_password(password_hash: str | None, password: str) -> bool:
    async with _slots:
        matches = await asyncio.to_thread(_verify, password_hash or _UNKNOWN_USER_HASH, password)
    return matches and password_hash is not None
