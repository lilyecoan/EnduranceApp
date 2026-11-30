"""Workout logs: what the athlete actually did, in their own words."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.base import get_db
from app.models.activity import Activity
from app.models.training import TrainingPlan, Workout
from app.models.user import User
from app.models.workout_log import WorkoutLog
from app.services.sources import AI_EXCLUDED_SOURCES
from app.services import session_edits, weekly_plan
from app.services.workout_load import estimate_load

router = APIRouter(prefix="/training", tags=["training"])

MAX_RANGE_DAYS = 120


class WorkoutLogIn(BaseModel):
    date: date
    slot: str = Field(default="main", pattern=r"^(main|strength|extra)$")
    sport: Optional[str] = Field(default=None, max_length=20)
    planned_name: Optional[str] = Field(default=None, max_length=200)
    planned_duration_min: Optional[float] = Field(default=None, ge=0, le=1440)
    planned_distance_m: Optional[float] = Field(default=None, ge=0, le=500_000)
    planned_load: Optional[float] = Field(default=None, ge=0, le=1000)
    status: Literal["completed", "skipped"] = "completed"
    actual_duration_min: Optional[float] = Field(default=None, ge=0, le=1440)
    actual_distance_m: Optional[float] = Field(default=None, ge=0, le=500_000)
    rpe: Optional[int] = Field(default=None, ge=1, le=10)
    avg_hr: Optional[int] = Field(default=None, ge=30, le=250)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def _trim(cls, v: Optional[str]) -> Optional[str]:
        return (v or "").strip() or None


class WorkoutLogOut(WorkoutLogIn):
    id: UUID
    load: float

    model_config = {"from_attributes": True}


@router.get("/logs", response_model=list[WorkoutLogOut])
async def list_logs(
    start: date = Query(...),
    end: date = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if end < start or (end - start) > timedelta(days=MAX_RANGE_DAYS):
        raise HTTPException(status_code=400, detail=f"Range must be 0-{MAX_RANGE_DAYS} days")
    result = await db.execute(
        select(WorkoutLog)
        .where(WorkoutLog.user_id == current_user.id, WorkoutLog.date >= start, WorkoutLog.date <= end)
        .order_by(WorkoutLog.date, WorkoutLog.slot)
    )
    return result.scalars().all()


@router.put("/logs", response_model=WorkoutLogOut)
async def save_log(
    payload: WorkoutLogIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create or replace the log for one session (one per day + slot)."""
    values = payload.model_dump()
    values["load"] = estimate_load(
        status=payload.status,
        planned_load=payload.planned_load,
        planned_duration_min=payload.planned_duration_min,
        planned_distance_m=payload.planned_distance_m,
        actual_duration_min=payload.actual_duration_min,
        actual_distance_m=payload.actual_distance_m,
        rpe=payload.rpe,
    )
    stmt = insert(WorkoutLog).values(user_id=current_user.id, **values)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_workout_log_user_date_slot",
        set_={k: stmt.excluded[k] for k in values if k not in ("date", "slot")},
    ).returning(WorkoutLog.id)
    log_id = (await db.execute(stmt)).scalar_one()
    await db.commit()
    return await db.get(WorkoutLog, log_id, populate_existing=True)


@router.delete("/logs/{log_id}", status_code=204)
async def delete_log(
    log_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        delete(WorkoutLog).where(WorkoutLog.id == log_id, WorkoutLog.user_id == current_user.id)
    )
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Log not found")
    await db.commit()



class ActivityOut(BaseModel):
    id: UUID
    source: str
    sport: str
    name: Optional[str] = None
    start_time: datetime
    duration_min: Optional[float] = None
    distance_m: Optional[float] = None
    avg_hr: Optional[int] = None
    elevation_gain_m: Optional[float] = None
    load: float
    # The source's own training-stress score, when it has one.
    load_from_source: bool
    used_for_coaching: bool


@router.get("/activities", response_model=list[ActivityOut])
async def list_activities(
    start: date = Query(...),
    end: date = Query(...),
    tz_offset_minutes: int = Query(default=0, ge=-14 * 60, le=14 * 60),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Synced or uploaded workouts whose start falls on the athlete's local
    dates start..end (inclusive)."""
    if end < start or (end - start) > timedelta(days=MAX_RANGE_DAYS):
        raise HTTPException(status_code=400, detail=f"Range must be 0-{MAX_RANGE_DAYS} days")
    offset = timedelta(minutes=tz_offset_minutes)
    lo = datetime.combine(start, time.min, tzinfo=timezone.utc) + offset
    hi = datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc) + offset
    rows = (await db.execute(
        select(Activity)
        .where(Activity.user_id == current_user.id, Activity.start_time >= lo, Activity.start_time < hi)
        .order_by(Activity.start_time)
    )).scalars().all()
    out = []
    for a in rows:
        minutes = (a.duration_seconds or 0) / 60 or None
        out.append(ActivityOut(
            id=a.id,
            source=a.source,
            sport=a.sport_type.value if a.sport_type else "other",
            name=a.name,
            start_time=a.start_time,
            duration_min=round(minutes, 1) if minutes else None,
            distance_m=a.distance_meters,
            avg_hr=a.avg_hr,
            elevation_gain_m=a.elevation_gain,
            load=round(a.tss) if a.tss else estimate_load(actual_duration_min=minutes),
            load_from_source=bool(a.tss),
            used_for_coaching=a.source not in AI_EXCLUDED_SOURCES,
        ))
    return out


def _monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


@router.get("/plan")
async def get_plan(
    week_start: date = Query(...),
    tz_offset_minutes: int = Query(default=0, ge=-14 * 60, le=14 * 60),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """The athlete's plan for the week starting `week_start` (snapped to Monday);
    generated from their data the first time it's asked for, then kept."""
    return await weekly_plan.get_week(db, current_user, _monday(week_start), tz_offset_minutes)


@router.post("/plan/regenerate")
async def regenerate_plan(
    week_start: date = Query(...),
    tz_offset_minutes: int = Query(default=0, ge=-14 * 60, le=14 * 60),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Rebuild the week from the latest data (e.g. after changing goal, race or injuries)."""
    monday = _monday(week_start)
    await weekly_plan.generate_and_store(db, current_user, monday, tz_offset_minutes)
    return await weekly_plan.get_week(db, current_user, monday, tz_offset_minutes)


class SessionEdit(BaseModel):
    # Named new_date internally: a field called "date" would shadow the type.
    new_date: Optional[date] = Field(default=None, alias="date")
    sport: Optional[Literal["Swim", "Bike", "Run", "Strength", "Cross", "Mobility"]] = None
    duration_min: Optional[int] = Field(default=None, ge=10, le=480)
    skipped: Optional[bool] = None


def _local_today(tz_offset_minutes: int) -> date:
    return (datetime.now(timezone.utc) - timedelta(minutes=tz_offset_minutes)).date()


async def _owned_session(db: AsyncSession, user: User, session_id: UUID) -> tuple[Workout, TrainingPlan]:
    w = await db.get(Workout, session_id)
    if w is None or w.user_id != user.id or w.training_plan_id is None:
        raise HTTPException(status_code=404, detail="Session not found")
    plan = await db.get(TrainingPlan, w.training_plan_id)
    return w, plan


@router.patch("/plan/sessions/{session_id}")
async def edit_session(
    session_id: UUID,
    payload: SessionEdit,
    tz_offset_minutes: int = Query(default=0, ge=-14 * 60, le=14 * 60),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Move, change sport or length, or skip a planned session. Moving onto a
    day that already has a session in the same slot swaps the two."""
    w, plan = await _owned_session(db, current_user, session_id)
    today = _local_today(tz_offset_minutes)
    if w.scheduled_date < today:
        raise HTTPException(status_code=400, detail="Past sessions can't be changed; log what you did instead.")
    inp = await weekly_plan.gather_inputs(db, current_user, plan.start_date, tz_offset_minutes)

    if payload.new_date is not None and payload.new_date != w.scheduled_date:
        if not (plan.start_date <= payload.new_date <= plan.end_date):
            raise HTTPException(status_code=400, detail="Sessions can only move within their week.")
        if payload.new_date < today:
            raise HTTPException(status_code=400, detail="Sessions can't move into the past.")
        slot = (w.target_zones or {}).get("slot", "main")
        others = (await db.execute(
            select(Workout).where(Workout.training_plan_id == plan.id, Workout.scheduled_date == payload.new_date,
                                  Workout.id != w.id)
        )).scalars().all()
        old_date = w.scheduled_date
        for other in others:
            if (other.target_zones or {}).get("slot", "main") == slot:
                session_edits.apply_change(other, inp, by="athlete", reason=f"Swapped with {w.name}", new_date=old_date)
                tz = dict(other.target_zones); tz["swapped_with"] = str(w.id); other.target_zones = tz
                session_edits.apply_change(w, inp, by="athlete", new_date=payload.new_date)
                tz = dict(w.target_zones); tz["swapped_with"] = str(other.id); w.target_zones = tz
                break
        else:
            session_edits.apply_change(w, inp, by="athlete", new_date=payload.new_date)
        w.target_zones = {**w.target_zones, "reason": f"Moved from {old_date.strftime('%A')}"}

    if payload.sport is not None or payload.duration_min is not None:
        sport = payload.sport or w.sport_type
        session_edits.apply_change(
            w, inp, by="athlete", sport=sport, minutes=payload.duration_min,
            kind=session_edits.kind_for(sport, session_edits.kind_of(w)) if payload.sport else None,
            reason="Changed by you",
        )
    if payload.skipped is not None:
        session_edits.apply_change(w, inp, by="athlete", skipped=payload.skipped,
                                   reason="Skipped by you" if payload.skipped else "Changed by you")
    await db.commit()
    return await weekly_plan.get_week(db, current_user, plan.start_date, tz_offset_minutes)


@router.post("/plan/sessions/{session_id}/restore")
async def restore_session(
    session_id: UUID,
    tz_offset_minutes: int = Query(default=0, ge=-14 * 60, le=14 * 60),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Undo every change to a session (and the session it was swapped with)."""
    w, plan = await _owned_session(db, current_user, session_id)
    if (w.target_zones or {}).get("changed_by") == "checkin" and session_edits.undo_checkin(w):
        await db.commit()
        return await weekly_plan.get_week(db, current_user, plan.start_date, tz_offset_minutes)
    partner_id = (w.target_zones or {}).get("swapped_with")
    session_edits.restore(w)
    if partner_id:
        partner = await db.get(Workout, UUID(partner_id))
        if partner is not None and partner.user_id == current_user.id:
            session_edits.restore(partner)
    await db.commit()
    return await weekly_plan.get_week(db, current_user, plan.start_date, tz_offset_minutes)
