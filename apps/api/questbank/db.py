from collections.abc import AsyncIterator

from anyio import CapacityLimiter, fail_after
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from questbank.errors import AppError
from questbank.settings import get_settings

# Gives every constraint a predictable name, so later migrations can drop or
# change it by name.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


settings = get_settings()
engine = create_engine(
    settings.database_url,
    pool_size=settings.db_pool_size,
    max_overflow=0,
    pool_timeout=5,  # fail fast when no connection comes free
    pool_pre_ping=True,  # replace connections that died
    connect_args={"prepare_threshold": None},  # safe behind a transaction pooler
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Busy(AppError):
    status_code = 503
    code = "busy"
    message = "A lot is going on right now. Try again in a moment"


# One request may need several threads, one after the other, and keeps its
# connection all the while. Without this line, 40 threads could wait for a
# connection while the requests that hold them wait for a thread: nobody moves.
# So a request first waits here for its turn. Two connections stay free for jobs.
turns = CapacityLimiter(settings.db_pool_size - 2)


async def get_session() -> AsyncIterator[Session]:
    try:
        with fail_after(10):
            await turns.acquire()
    except TimeoutError:
        raise Busy(headers={"Retry-After": "5"}) from None
    try:
        with SessionLocal() as session:
            yield session
    finally:
        turns.release()
