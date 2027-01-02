"""What to train today, how much, and what you did last time."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import ColumnElement, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from questbank.errors import Conflict, NotFound
from questbank.helpers.gym.models import ExerciseRow, SetRow, TemplateRow, WorkoutRow
from questbank.helpers.gym.rules import (
    SetDone,
    Target,
    estimated_one_rep_max,
    from_kg,
    merge_makeup,
    muscles_in,
    next_target,
    pick,
    to_kg,
    weight_step,
)
from questbank.helpers.gym.schemas import (
    ExerciseIn,
    ExerciseOut,
    GymView,
    PlannedExercise,
    ProgressPoint,
    RecordOut,
    SavedSetOut,
    SetIn,
    SetOut,
    SetPatch,
    TargetOut,
    TemplateIn,
    TemplateOut,
    WorkoutIn,
    WorkoutOut,
)
from questbank.identity.domain import User
from questbank.ownership import owned_or_404
from questbank.quests.domain import local_day
from questbank.quests.models import OccurrenceRow
from questbank.quests.repository import QuestRepository
from questbank.quests.service import OccurrenceSettled
from questbank.quests.settlement import SETTLE_AFTER

RECORDS = text((Path(__file__).parent / "records.sql").read_text())
RESTED_AFTER = timedelta(hours=48)


class ExerciseExists(Conflict):
    code = "exercise_exists"
    message = "You already have an exercise with this name"


@dataclass(frozen=True)
class Plan:
    muscles: Sequence[str]
    exercise_ids: Sequence[UUID]
    source: Literal["ask", "saved", "repeat", "fresh"]
    forgiven: Sequence[str] = ()
    repeats: date | None = None


@dataclass(frozen=True)
class LastTime:
    day: date
    sets: list[SetDone]


class GymHelper:
    def __init__(self, db: Session, now: Callable[[], datetime]) -> None:
        self._db = db
        self._quests = QuestRepository(db)
        self._now = now

    # --- The plan ---

    def view(self, user: User, occurrence: OccurrenceRow) -> GymView:
        workout = self._workout(occurrence.id)
        if workout:
            plan = Plan(workout.muscles, workout.exercise_ids, "saved")
        else:
            plan = self._plan(user, occurrence)
        return self._show(user, plan, workout)

    def choose(
        self, user: User, occurrence: OccurrenceRow, choice: WorkoutIn
    ) -> GymView:
        self._must_be_open(user, occurrence)
        muscles = tuple(dict.fromkeys(choice.muscles))
        if choice.exercise_ids is not None:
            ids = list(dict.fromkeys(choice.exercise_ids))
            if len(self._exercises(user, ids)) != len(ids):
                raise NotFound()  # unknown, or somebody else's own exercise
            plan = Plan(muscles, ids, "saved")
        else:
            plan = self._suggest(user, occurrence, muscles, choice.fresh)
        workout = self._save(user, occurrence, plan)
        self._db.commit()
        plan = replace(plan, exercise_ids=workout.exercise_ids)
        return self._show(user, plan, workout)

    def _plan(self, user: User, occurrence: OccurrenceRow) -> Plan:
        """Before anything is saved: what does the title or the note say?"""
        muscles = _muscles_of(occurrence)
        makeup = self._quests.makeup_merged_into(occurrence.id)
        missed = _muscles_of(makeup.missed) if makeup else ()
        day = merge_makeup(missed, muscles, self._trained_lately(user))
        if not day.muscles:
            return Plan((), (), "ask", day.forgiven)
        return self._suggest(user, occurrence, day.muscles, False, day.forgiven)

    def _suggest(
        self,
        user: User,
        occurrence: OccurrenceRow,
        muscles: Sequence[str],
        fresh: bool,
        forgiven: Sequence[str] = (),
    ) -> Plan:
        """The last workout of exactly this split, or the rules."""
        if not fresh:
            split = list(muscles)
            last = self._db.scalar(
                select(WorkoutRow)
                .where(
                    WorkoutRow.user_id == user.id,
                    WorkoutRow.occurrence_id != occurrence.id,
                    # Two lists with the same things in them contain each other
                    WorkoutRow.muscles.contains(split),
                    WorkoutRow.muscles.contained_by(split),
                    WorkoutRow.id.in_(select(SetRow.workout_id)),
                )
                .order_by(WorkoutRow.done_on.desc())
                .limit(1)
            )
            if last:
                ids = last.exercise_ids
                return Plan(muscles, ids, "repeat", forgiven, last.done_on)
        by_muscle: dict[str, list[UUID]] = defaultdict(list)
        for row in self._db.scalars(
            select(ExerciseRow)
            .where(_visible(user), ExerciseRow.muscle.in_(muscles))
            .order_by(ExerciseRow.rank, ExerciseRow.name)
        ):
            if _has_equipment(user, row):
                by_muscle[row.muscle].append(row.id)
        return Plan(muscles, pick(muscles, by_muscle), "fresh", forgiven)

    def _trained_lately(self, user: User) -> set[str]:
        since = self._now() - RESTED_AFTER
        stmt = (
            select(ExerciseRow.muscle)
            .join(SetRow, SetRow.exercise_id == ExerciseRow.id)
            .join(WorkoutRow, SetRow.workout_id == WorkoutRow.id)
            .where(WorkoutRow.user_id == user.id, SetRow.created_at > since)
        )
        return set(self._db.scalars(stmt))

    def is_rested(self, user: User, missed: OccurrenceRow) -> bool:
        """False: everything in this missed workout was trained in the last 48
        hours, so the makeup would do more harm than good."""
        muscles = set(_muscles_of(missed))
        return not muscles or not muscles <= self._trained_lately(user)

    def _show(self, user: User, plan: Plan, workout: WorkoutRow | None) -> GymView:
        rows = self._exercises(user, plan.exercise_ids)
        last = self._last_time(user, plan.exercise_ids, workout)
        today = self._sets(workout)
        return GymView(
            unit=user.units,
            muscles=list(plan.muscles),
            forgiven=list(plan.forgiven),
            source=plan.source,
            repeats=plan.repeats,
            exercises=[
                _planned(user, rows[i], last.get(i), today.get(i, []))
                for i in plan.exercise_ids
            ],
            templates=self.templates(user),
        )

    def _last_time(
        self, user: User, exercise_ids: Iterable[UUID], today: WorkoutRow | None
    ) -> dict[UUID, LastTime]:
        """Each exercise's most recent sets, from whichever workout had them."""
        newest = func.dense_rank().over(
            partition_by=SetRow.exercise_id, order_by=WorkoutRow.done_on.desc()
        )
        ranked = (
            select(
                SetRow.exercise_id,
                SetRow.reps,
                SetRow.weight_kg,
                SetRow.created_at,
                WorkoutRow.done_on,
                newest.label("place"),
            )
            .join(WorkoutRow, SetRow.workout_id == WorkoutRow.id)
            .where(
                WorkoutRow.user_id == user.id,
                SetRow.exercise_id.in_(list(exercise_ids)),
                WorkoutRow.id != today.id if today else text("true"),
            )
            .subquery()
        )
        found: dict[UUID, LastTime] = {}
        rows = self._db.execute(
            select(ranked).where(ranked.c.place == 1).order_by(ranked.c.created_at)
        )
        for row in rows:
            last = found.setdefault(row.exercise_id, LastTime(row.done_on, []))
            weight = from_kg(float(row.weight_kg), user.units)
            last.sets.append(SetDone(row.reps, weight))
        return found

    # --- Sets ---

    def add_set(
        self, user: User, occurrence: OccurrenceRow, entry: SetIn
    ) -> SavedSetOut:
        if entry.id and (sent_before := self._db.get(SetRow, entry.id)):
            owned_or_404(self._db.get(WorkoutRow, sent_before.workout_id), user.id)
            return SavedSetOut(**_set(user, sent_before).model_dump(), new_record=False)
        self._must_be_open(user, occurrence)
        if not self._exercises(user, [entry.exercise_id]):
            raise NotFound()
        workout = self._workout(occurrence.id)
        if workout is None:  # the first set says: this plan it is
            workout = self._save(user, occurrence, self._plan(user, occurrence))
        if entry.exercise_id not in workout.exercise_ids:
            workout.exercise_ids = [*workout.exercise_ids, entry.exercise_id]
        before = self._best(user, entry.exercise_id)
        kg = to_kg(entry.weight, user.units)
        row = SetRow(
            id=entry.id or uuid4(),
            workout_id=workout.id,
            exercise_id=entry.exercise_id,
            weight_kg=kg,
            reps=entry.reps,
        )
        self._db.add(row)
        self._db.commit()
        record = before is not None and estimated_one_rep_max(kg, entry.reps) > before
        return SavedSetOut(**_set(user, row).model_dump(), new_record=record)

    def change_set(self, user: User, set_id: UUID, change: SetPatch) -> SetOut:
        row = self._my_set(user, set_id)
        row.weight_kg = to_kg(change.weight, user.units)  # type: ignore[assignment]
        row.reps = change.reps
        self._db.commit()
        return _set(user, row)

    def delete_set(self, user: User, set_id: UUID) -> None:
        self._db.delete(self._my_set(user, set_id))
        self._db.commit()

    def _my_set(self, user: User, set_id: UUID) -> SetRow:
        row = self._db.get(SetRow, set_id)
        workout = self._db.get_one(WorkoutRow, row.workout_id) if row else None
        mine = owned_or_404(workout, user.id)
        assert row is not None
        occurrence = self._db.get_one(OccurrenceRow, mine.occurrence_id)
        self._must_be_open(user, occurrence)
        return row

    def _best(self, user: User, exercise_id: UUID) -> float | None:
        """In kg, over everything so far. None: never done."""
        stmt = (
            select(SetRow.weight_kg, SetRow.reps)
            .join(WorkoutRow, SetRow.workout_id == WorkoutRow.id)
            .where(WorkoutRow.user_id == user.id, SetRow.exercise_id == exercise_id)
        )
        done = self._db.execute(stmt).all()
        return max((estimated_one_rep_max(float(w), r) for w, r in done), default=None)

    # --- Templates ---

    def templates(self, user: User) -> list[TemplateOut]:
        rows = self._db.scalars(
            select(TemplateRow)
            .where(TemplateRow.user_id == user.id)
            .order_by(TemplateRow.name)
        )
        return [TemplateOut.model_validate(row) for row in rows]

    def save_template(self, user: User, new: TemplateIn) -> list[TemplateOut]:
        ids = list(dict.fromkeys(new.exercise_ids))
        if len(self._exercises(user, ids)) != len(ids):
            raise NotFound()
        plan = {"muscles": list(dict.fromkeys(new.muscles)), "exercise_ids": ids}
        row = insert(TemplateRow).values(user_id=user.id, name=new.name, **plan)
        self._db.execute(
            row.on_conflict_do_update(index_elements=["user_id", "name"], set_=plan)
        )
        self._db.commit()
        return self.templates(user)

    def delete_template(self, user: User, template_id: UUID) -> None:
        row = owned_or_404(self._db.get(TemplateRow, template_id), user.id)
        self._db.delete(row)
        self._db.commit()

    # --- Looking back ---

    def records(self, user: User) -> list[RecordOut]:
        rows = self._db.execute(RECORDS, {"user_id": user.id})
        return [
            RecordOut(
                exercise_id=row.exercise_id,
                name=row.name,
                weight=from_kg(float(row.weight_kg), user.units),
                reps=row.reps,
                done_on=row.done_on,
            )
            for row in rows
        ]

    def history(self, user: User, exercise_id: UUID) -> list[ProgressPoint]:
        """Every time this exercise was done, oldest first."""
        if not self._exercises(user, [exercise_id]):
            raise NotFound()
        days: dict[date, list[SetDone]] = defaultdict(list)
        stmt = (
            select(WorkoutRow.done_on, SetRow.weight_kg, SetRow.reps)
            .join(WorkoutRow, SetRow.workout_id == WorkoutRow.id)
            .where(WorkoutRow.user_id == user.id, SetRow.exercise_id == exercise_id)
            .order_by(WorkoutRow.done_on, SetRow.created_at)
        )
        for day, kg, reps in self._db.execute(stmt):
            days[day].append(SetDone(reps, from_kg(float(kg), user.units)))
        return [
            ProgressPoint(
                day=day,
                sets=[TargetOut.model_validate(s) for s in sets],
                estimated_max=max(
                    estimated_one_rep_max(s.weight, s.reps) for s in sets
                ),
            )
            for day, sets in days.items()
        ]

    def workouts(self, user: User) -> list[WorkoutOut]:
        """The last 100, newest first, in one query."""
        stmt = (
            select(
                WorkoutRow.occurrence_id,
                WorkoutRow.done_on,
                WorkoutRow.muscles,
                func.array_agg(ExerciseRow.name.distinct()).label("names"),
                func.count(SetRow.id).label("total"),
            )
            .join(SetRow, SetRow.workout_id == WorkoutRow.id)
            .join(ExerciseRow, SetRow.exercise_id == ExerciseRow.id)
            .where(WorkoutRow.user_id == user.id)
            .group_by(WorkoutRow.id)
            .order_by(WorkoutRow.done_on.desc())
            .limit(100)
        )
        return [
            WorkoutOut(
                occurrence_id=row.occurrence_id,
                done_on=row.done_on,
                muscles=row.muscles,
                exercises=row.names,
                total_sets=row.total,
            )
            for row in self._db.execute(stmt)
        ]

    # --- The catalogue ---

    def search(self, user: User, muscle: str | None, query: str) -> list[ExerciseRow]:
        stmt = select(ExerciseRow).where(_visible(user))
        if muscle:
            stmt = stmt.where(ExerciseRow.muscle == muscle)
        if query:
            stmt = stmt.where(ExerciseRow.name.icontains(query, autoescape=True))
        rows = self._db.scalars(stmt.order_by(ExerciseRow.rank, ExerciseRow.name))
        return [row for row in rows if _has_equipment(user, row)]

    def create_exercise(self, user: User, new: ExerciseIn) -> ExerciseRow:
        row = ExerciseRow(
            **new.model_dump(), owner_id=user.id, rank=9, cues=[]
        )  # rank 9: after everything in the catalogue
        self._db.add(row)
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise ExerciseExists() from None
        return row

    # --- Small things ---

    def _workout(self, occurrence_id: UUID) -> WorkoutRow | None:
        return self._db.scalar(
            select(WorkoutRow).where(WorkoutRow.occurrence_id == occurrence_id)
        )

    def _save(self, user: User, occurrence: OccurrenceRow, plan: Plan) -> WorkoutRow:
        row = self._workout(occurrence.id) or WorkoutRow(
            user_id=user.id,
            occurrence_id=occurrence.id,
            done_on=local_day(self._now(), user.timezone),
        )
        # A new plan never hides sets that you already did today
        done = self._sets(row) if row.id else {}
        ids = dict.fromkeys([*plan.exercise_ids, *done])
        row.muscles, row.exercise_ids = list(plan.muscles), list(ids)
        self._db.add(row)
        self._db.flush()
        return row

    def _exercises(self, user: User, ids: Iterable[UUID]) -> dict[UUID, ExerciseRow]:
        stmt = select(ExerciseRow).where(_visible(user), ExerciseRow.id.in_(list(ids)))
        return {row.id: row for row in self._db.scalars(stmt)}

    def _sets(self, workout: WorkoutRow | None) -> dict[UUID, list[SetRow]]:
        found: dict[UUID, list[SetRow]] = defaultdict(list)
        if workout:
            stmt = select(SetRow).where(SetRow.workout_id == workout.id)
            for row in self._db.scalars(stmt.order_by(SetRow.created_at)):
                found[row.exercise_id].append(row)
        return found

    def _must_be_open(self, user: User, occurrence: OccurrenceRow) -> None:
        """Until 3 a.m., like settlement. Afterwards the day is history."""
        today = local_day(self._now() - SETTLE_AFTER, user.timezone)
        makeup = self._quests.makeup_of(occurrence.id)
        last_day = makeup.due_date if makeup else occurrence.local_date
        if last_day < today:
            raise OccurrenceSettled()


def _muscles_of(occurrence: OccurrenceRow) -> tuple[str, ...]:
    """Today's note says more than the quest's title."""
    return muscles_in(occurrence.focus_note or "") or muscles_in(occurrence.quest.title)


def _visible(user: User) -> ColumnElement[bool]:
    return or_(ExerciseRow.owner_id.is_(None), ExerciseRow.owner_id == user.id)


def _has_equipment(user: User, row: ExerciseRow) -> bool:
    """Nothing chosen in the profile means: a normal gym, with everything."""
    return (
        not user.equipment
        or row.equipment in (*user.equipment, "bodyweight")
        or row.owner_id is not None
    )


def _planned(
    user: User, row: ExerciseRow, last: LastTime | None, sets: list[SetRow]
) -> PlannedExercise:
    target: Target | None = None
    if last:
        step = weight_step(row.muscle, user.units)
        target = next_target(last.sets, step=step)
    return PlannedExercise(
        **ExerciseOut.model_validate(row).model_dump(),
        last_on=last.day if last else None,
        last=[TargetOut.model_validate(s) for s in last.sets] if last else [],
        target=TargetOut.model_validate(target) if target else None,
        sets=[_set(user, s) for s in sets],
    )


def _set(user: User, row: SetRow) -> SetOut:
    return SetOut(
        id=row.id, weight=from_kg(float(row.weight_kg), user.units), reps=row.reps
    )
