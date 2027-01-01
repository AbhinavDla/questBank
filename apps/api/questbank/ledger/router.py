from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from questbank.db import get_session
from questbank.errors import Conflict
from questbank.identity.dependencies import CurrentUser
from questbank.identity.domain import User
from questbank.identity.service import utc_now
from questbank.ledger.domain import Account
from questbank.ledger.models import PledgeRow
from questbank.ledger.money import Money
from questbank.ledger.repository import LedgerRepository, Memo, transfer
from questbank.ledger.schemas import (
    DepositIn,
    PlannedShareOut,
    PledgeIn,
    PledgeOut,
    PreviewOut,
    SummaryOut,
    TransactionOut,
)
from questbank.ledger.service import PledgeService, period_percent
from questbank.pagination import Page, Paging
from questbank.quests.domain import local_day

router = APIRouter(tags=["ledger"])
Db = Annotated[Session, Depends(get_session)]
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=64)]


class PledgeLocked(Conflict):
    code = "pledge_locked"
    message = "Locked pledges can't be edited"


def get_pledge_service(db: Db) -> PledgeService:
    return PledgeService(db, utc_now)


Pledges = Annotated[PledgeService, Depends(get_pledge_service)]


def _summary(db: Session, user_id: UUID) -> SummaryOut:
    return SummaryOut.build(LedgerRepository(db).balances(user_id))


def _pledge(db: Session, user: User, row: PledgeRow) -> PledgeOut:
    ledger = LedgerRepository(db)
    balances = ledger.balances(user.id, row.id)
    return PledgeOut(
        id=row.id,
        status=row.status,
        money_cents=row.money_cents,
        starts_on=row.starts_on,
        ends_on=row.ends_on,
        percent_of_period=period_percent(row, local_day(utc_now(), user.timezone)),
        locked=balances[Account.LOCKED],
        at_risk=balances[Account.AT_RISK],
        earned_back=balances[Account.EARNED_BACK],
        forfeited=balances[Account.FORFEITED],
        earned_total=ledger.paid_into(user.id, Account.EARNED_BACK, row.id),
        forfeited_total=ledger.paid_into(user.id, Account.FORFEITED, row.id),
    )


@router.post("/wallet/deposits", status_code=status.HTTP_201_CREATED)
def deposit(body: DepositIn, user: CurrentUser, db: Db, key: Key) -> SummaryOut:
    transfer(
        LedgerRepository(db),
        user.id,
        f"deposit:{key}",
        Money(body.amount_cents),
        Account.EXTERNAL,
        Account.WALLET,
        Memo("Money set aside"),
    )
    db.commit()
    return _summary(db, user.id)


@router.post("/pledges/preview")
def preview_pledge(body: PledgeIn, user: CurrentUser, pledges: Pledges) -> PreviewOut:
    plan = pledges.preview(user, body.terms())
    return PreviewOut(
        total_cents=sum(p.amount.cents for p in plan),
        shares=[
            PlannedShareOut(day=p.day, title=p.quest.title, share_cents=p.amount.cents)
            for p in plan
        ],
    )


@router.post("/pledges", status_code=status.HTTP_201_CREATED)
def lock_pledge(
    body: PledgeIn, user: CurrentUser, db: Db, pledges: Pledges, key: Key
) -> PledgeOut:
    return _pledge(db, user, pledges.lock(user, body.terms(), key))


@router.get("/pledges")
def list_pledges(user: CurrentUser, db: Db, pledges: Pledges) -> list[PledgeOut]:
    return [_pledge(db, user, row) for row in pledges.list_for(user)]


@router.get("/pledges/{pledge_id}")
def get_pledge(
    pledge_id: UUID, user: CurrentUser, db: Db, pledges: Pledges
) -> PledgeOut:
    return _pledge(db, user, pledges.get(user, pledge_id))


@router.patch("/pledges/{pledge_id}", status_code=status.HTTP_409_CONFLICT)
def change_pledge(pledge_id: UUID, user: CurrentUser, pledges: Pledges) -> None:
    """Here to say no, and why. A 405 would leave people guessing."""
    pledges.get(user, pledge_id)
    raise PledgeLocked()


@router.get("/ledger/summary")
def summary(user: CurrentUser, db: Db) -> SummaryOut:
    return _summary(db, user.id)


@router.get("/ledger/transactions")
def transactions(user: CurrentUser, db: Db, query: Paging) -> Page[TransactionOut]:
    rows = LedgerRepository(db).history(user.id, query)
    return Page[TransactionOut].build(rows, query, TransactionOut.build)
