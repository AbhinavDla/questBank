from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.error_handlers import install as install_error_handlers
from questbank.identity.router import router as identity_router
from questbank.ledger.router import router as ledger_router
from questbank.observability import RequestIdMiddleware, configure_logging
from questbank.quests.progress_router import router as progress_router
from questbank.quests.router import router as quests_router
from questbank.scheduler import lifespan
from questbank.security_headers import security_middleware
from questbank.settings import get_settings

configure_logging()
app = FastAPI(title="QuestBank", lifespan=lifespan)
install_error_handlers(app)
app.middleware("http")(security_middleware(set(get_settings().web_origins)))
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().web_origins,  # exact origins, never "*"
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Idempotency-Key"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestIdMiddleware)  # added last, so it is outermost
app.include_router(identity_router)
app.include_router(quests_router)
app.include_router(ledger_router)
app.include_router(progress_router)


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
