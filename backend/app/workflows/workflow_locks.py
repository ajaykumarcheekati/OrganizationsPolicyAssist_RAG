import asyncio
import hashlib


LOCK_COUNT = 64

_locks = [
    asyncio.Lock()
    for _ in range(LOCK_COUNT)
]


def get_request_lock(request_id: str):

    digest = hashlib.sha256(
        request_id.encode("utf-8")
    ).digest()

    index = int.from_bytes(
        digest[:4],
        byteorder="big"
    ) % LOCK_COUNT

    return _locks[index]