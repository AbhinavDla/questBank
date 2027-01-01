from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.observability import INSTANCE

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    """Is this process running? Never touches anything else."""
    return {"status": "ok", "instance": INSTANCE}


@router.get("/ready")
def ready(
    response: Response, db: Annotated[Session, Depends(get_session)]
) -> dict[str, str]:
    """Can this copy serve users now? The load balancer asks this one.

    Redis isn't checked: without it we're slower, not broken."""
    try:
        db.execute(text("SET LOCAL statement_timeout = '1s'"))
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "unreachable"}
    return {"status": "ok", "database": "ok"}


# The old address. Goes away once every deploy uses /health/ready.
router.get("", deprecated=True)(ready)
