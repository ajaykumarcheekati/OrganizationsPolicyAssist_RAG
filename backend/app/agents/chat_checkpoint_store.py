import os

from contextlib import asynccontextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver


DEFAULT_DB_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "checkpoints"
    / "hr_conversations.db"
)


@asynccontextmanager
async def get_chat_checkpointer():
    db_path = Path(
        os.getenv(
            "CHAT_CHECKPOINT_DB_PATH",
            str(DEFAULT_DB_PATH),
        )
    )
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with AsyncSqliteSaver.from_conn_string(
        str(db_path)
    ) as checkpointer:
        yield checkpointer
