from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import get_settings
from app.db.session import get_db_session
from app.schemas.common import HealthResponse
from app.services.health_service import check_db_connectivity

router = APIRouter(tags=["health"])

DbDep = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    include_in_schema=True,
)
async def health_check(db: DbDep) -> HealthResponse:
    settings = get_settings()
    db_ok = await check_db_connectivity(db)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        version=settings.app_version,
        environment=settings.environment,
        db_connected=db_ok,
    )
