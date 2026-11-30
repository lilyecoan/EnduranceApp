"""The athlete's daily check-in: numbers they read off their watch or scale,
plus how they feel. Works with no device connected at all."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.base import get_db
from app.models.activity import Activity
from app.models.recovery import RecoveryMetric
from app.models.training import Workout
from app.models.workout_log import WorkoutLog
from app.models.user import User
from app.services import sync, weekly_plan
from app.services.checkin_adjust import CheckInSignals, adjust_sessions
from app.services.profile_service import get_or_create_medical_profile
from app.services.sources import AI_EXCLUDED_SOURCES

router = APIRouter(prefix="/wellness", tags=["wellness"])

SOURCE = "manual"
FIELDS = ("resting_hr", "hrv_rmssd", "sleep_duration_seconds", "weight_kg",
          "sleep_quality", "soreness", "energy", "checkin_notes")


class CheckIn(BaseModel):
    date: date
    resting_hr: Optional[int] = Field(default=None, ge=20, le=150)
    # rMSSD, as Garmin, WHOOP and Oura report it (Apple's SDNN isn't comparable).
    hrv_rmssd: Optional[float] = Field(default=None, ge=1, le=300)
    sleep_duration_seconds: Optional[int] = Field(default=None, ge=0, le=24 * 3600)
    weight_kg: Optional[float] = Field(default=None, ge=20, le=320)
    sleep_quality: Optional[int] = Field(default=None, ge=1, le=5)
    soreness: Optional[int] = Field(default=None, ge=1, le=5)
    energy: Optional[int] = Field(default=None, ge=1, le=5)
    checkin_notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("checkin_notes")
    @classmethod
    def _trim(cls, v: Optional[str]) -> Optional[str]:
        return (v or "").strip() or None

    @field_validator("date")
    @classmethod
    def _not_future(cls, v: date) -> date:
        if v > date.today() + timedelta(days=1):  # +1: athlete may be ahead of server time zone
            raise ValueError("Check-ins can't be in the future")
        return v


@router.get("/checkins", response_model=list[CheckIn])
async def list_checkins(
    days: int = Query(default=14, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RecoveryMetric)
        .where(RecoveryMetric.user_id == current_user.id, RecoveryMetric.source == SOURCE,
               RecoveryMetric.date >= date.today() - timedelta(days=days))
        .order_by(RecoveryMetric.date.desc())
    )
    return [CheckIn(date=r.date, **{f: getattr(r, f) for f in FIELDS}) for r in result.scalars()]


class PlanChange(BaseModel):
    session_id: str
    before: str
    after: str
    reason: str


class CheckInResult(BaseModel):
    checkin: CheckIn
    # Changes made to that day's planned sessions because of this check-in.
    plan_changes: list[PlanChange] = []
    advice: list[str] = []
    sources: list[dict] = []


_DONE_SPORT = {"swimming": "Swim", "cycling": "Bike", "running": "Run", "strength": "Strength"}


@router.put("/checkins", response_model=CheckInResult)
async def save_checkin(
    payload: CheckIn,
    tz_offset_minutes: int = Query(default=0, ge=-14 * 60, le=14 * 60),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create or replace the check-in for one day, then adjust that day's
    planned sessions to it (pain, illness, low energy, glucose issues)."""
    values = payload.model_dump()
    if all(values[f] is None for f in FIELDS):
        raise HTTPException(status_code=400, detail="Fill in at least one field")
    await sync.upsert_recovery(db, current_user.id, SOURCE, [values])

    workouts = (await db.execute(
        select(Workout).where(Workout.user_id == current_user.id, Workout.scheduled_date == payload.date,
                              Workout.training_plan_id.is_not(None))
    )).scalars().all()
    changes, advice, sources = [], [], []
    if workouts:
        offset = timedelta(minutes=tz_offset_minutes)
        day_start = datetime.combine(payload.date, time.min, tzinfo=timezone.utc) + offset
        acts = (await db.execute(
            select(Activity.sport_type).where(Activity.user_id == current_user.id, Activity.start_time >= day_start,
                                              Activity.start_time < day_start + timedelta(days=1))
        )).scalars().all()
        logged = (await db.execute(
            select(WorkoutLog.sport).where(WorkoutLog.user_id == current_user.id, WorkoutLog.date == payload.date,
                                           WorkoutLog.status == "completed")
        )).scalars().all()
        done = {_DONE_SPORT.get(a.value, "") for a in acts if a} | {s for s in logged if s}
        medical = await get_or_create_medical_profile(db, current_user)
        signals = CheckInSignals(
            notes=payload.checkin_notes or "", soreness=payload.soreness, energy=payload.energy,
            sleep_quality=payload.sleep_quality, has_type1_diabetes=bool(medical.has_type1_diabetes),
        )
        monday = payload.date - timedelta(days=payload.date.weekday())
        inp = await weekly_plan.gather_inputs(db, current_user, monday, tz_offset_minutes)
        adjusted, advice, sources = adjust_sessions(workouts, signals, inp, done)
        changes = [PlanChange(**vars(a)) for a in adjusted]
    await db.commit()
    return CheckInResult(checkin=payload, plan_changes=changes, advice=advice, sources=sources)



class HistoryDay(BaseModel):
    date: date
    resting_hr: Optional[int] = None
    hrv_rmssd: Optional[float] = None
    hrv_sdnn: Optional[float] = None
    sleep_hours: Optional[float] = None
    steps: Optional[int] = None
    ctl: Optional[float] = None
    atl: Optional[float] = None
    tsb: Optional[float] = None
    sleep_quality: Optional[int] = None
    energy: Optional[int] = None
    soreness: Optional[int] = None


# Same order the dashboard snapshot uses: the athlete's own check-in first.
_PRIORITY = {"manual": 0, "intervals_icu": 1, "health_auto_export": 2, "file_upload": 3}
_HISTORY_FIELDS = ("resting_hr", "hrv_rmssd", "hrv_sdnn", "steps", "ctl", "atl",
                   "sleep_quality", "energy", "soreness")


@router.get("/history", response_model=list[HistoryDay])
async def wellness_history(
    days: int = Query(default=30, ge=7, le=180),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """One row per day, each field taken from the highest-priority source that has it."""
    rows = (await db.execute(
        select(RecoveryMetric).where(
            RecoveryMetric.user_id == current_user.id,
            RecoveryMetric.date >= date.today() - timedelta(days=days),
            RecoveryMetric.source.not_in(AI_EXCLUDED_SOURCES),
        )
    )).scalars().all()
    by_day: dict[date, list[RecoveryMetric]] = {}
    for r in rows:
        by_day.setdefault(r.date, []).append(r)
    out = []
    for day in sorted(by_day):
        ranked = sorted(by_day[day], key=lambda r: _PRIORITY.get(r.source, 9))
        pick = lambda f: next((getattr(r, f) for r in ranked if getattr(r, f) is not None), None)  # noqa: E731
        values = {f: pick(f) for f in _HISTORY_FIELDS}
        sleep = pick("sleep_duration_seconds")
        values["sleep_hours"] = round(sleep / 3600, 2) if sleep else None
        if values["ctl"] is not None and values["atl"] is not None:
            values["tsb"] = round(values["ctl"] - values["atl"], 1)
        out.append(HistoryDay(date=day, **values))
    return out
