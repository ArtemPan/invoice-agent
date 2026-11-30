from fastapi import APIRouter, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from invoice_agent.api.dependencies import SessionDep
from invoice_agent.api.errors import ApiError
from invoice_agent.api.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(session: SessionDep) -> HealthOut:
    try:
        await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as error:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE, "database_unavailable", "the database is not reachable"
        ) from error
    return HealthOut(status="ok")


@router.get("/live")
@router.head("/live", include_in_schema=False)
async def live() -> HealthOut:
    return HealthOut(status="ok")
