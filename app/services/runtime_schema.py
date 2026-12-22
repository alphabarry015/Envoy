from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schema_0026 import SCHEMA_0026_STATEMENTS

logger = logging.getLogger("envoy.runtime_schema")
_ready = False


async def ensure_runtime_schema(db: AsyncSession) -> None:
    """Apply the idempotent 0026 schema once per process.

    Production runs on Vercel without a migration job.  The advisory lock
    serializes concurrent cold starts; every DDL statement is idempotent.
    """
    global _ready
    if _ready:
        return
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext('envoy_schema_0026'))")
    )
    for statement in SCHEMA_0026_STATEMENTS:
        await db.execute(text(statement))
    await db.commit()
    _ready = True
    logger.info("Runtime schema 0026 ready")
