"""
Health check service.

Intentionally thin — exists purely to keep direct DB access
out of the route layer and make the check independently testable.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger

logger = get_logger(__name__)


async def check_db_connectivity(db: AsyncSession) -> bool:
    """Ping the database with a trivial query. Returns True if reachable."""
    try:
        await db.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.warning("health.db_check_failed", error=str(exc))
        return False
