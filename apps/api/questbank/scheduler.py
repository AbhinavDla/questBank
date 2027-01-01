from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI

from questbank.db import SessionLocal
from questbank.identity.service import utc_now
from questbank.wiring import settle


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        lambda: settle(SessionLocal, utc_now()),
        "interval",
        minutes=15,
        id="settlement",
        max_instances=1,  # never two at once in this process
        coalesce=True,  # after a pause, run once, not once per missed slot
    )
    scheduler.start()
    yield  # the app serves requests here
    scheduler.shutdown(wait=True)
