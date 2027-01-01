from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.error_handlers import install as install_error_handlers
from questbank.identity.router import router as identity_router
from questbank.observability import RequestIdMiddleware, configure_logging
from questbank.quests.router import router as quests_router

configure_logging()
app = FastAPI(title="QuestBank")
install_error_handlers(app)
app.add_middleware(RequestIdMiddleware)
app.include_router(identity_router)
app.include_router(quests_router)


@app.get("/health", response_model=None)
def health(
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, str] | JSONResponse:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503, content={"status": "error", "database": "unreachable"}
        )
    return {"status": "ok", "database": "ok"}
