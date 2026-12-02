"""Changing a planned session while remembering the original.

Used by the athlete's own edits (move, change sport, change length, skip) and
by automatic adjustments from a check-in. The first change stores the
session's original values in ``target_zones["original"]`` so it can always be
restored exactly; later changes keep that first original.
"""
from datetime import date
from typing import Optional

from app.models.training import Workout, WorkoutType
from app.services.plan_generator import IF, WORKOUT_TYPE, ZONE_LABEL, PlanInputs, describe, session_load

SPORTS = ("Swim", "Bike", "Run", "Strength", "Cross", "Mobility")
EASY = {"recovery", "technique", "endurance", "long"}
HARD = {"tempo", "sweetspot", "intervals", "brick"}

# The kinds each sport supports, and what an easy/hard session becomes in it.
VALID_KINDS = {
    "Swim": {"technique", "endurance", "intervals"},
    "Bike": {"recovery", "endurance", "long", "tempo", "sweetspot", "intervals", "brick"},
    "Run": {"recovery", "endurance", "long", "tempo", "intervals"},
    "Strength": {"strength"},
    "Cross": {"recovery", "endurance", "long", "intervals"},
    "Mobility": {"recovery"},
}
EASY_EQUIV = {"Swim": "endurance", "Bike": "endurance", "Run": "endurance", "Cross": "endurance", "Strength": "strength", "Mobility": "recovery"}
HARD_EQUIV = {"Swim": "intervals", "Bike": "sweetspot", "Run": "tempo", "Cross": "intervals", "Strength": "strength", "Mobility": "recovery"}

_FIELDS = ("scheduled_date", "sport_type", "workout_type", "name", "description",
           "planned_duration_minutes", "planned_distance_km", "planned_tss")


def kind_of(w: Workout) -> str:
    return (w.target_zones or {}).get("kind") or "endurance"


def kind_for(sport: str, current_kind: str, easy_only: bool = False) -> str:
    """The closest session kind for ``sport`` to the current one."""
    if current_kind in VALID_KINDS.get(sport, set()) and not (easy_only and current_kind in HARD):
        return current_kind
    if sport == "Swim" and current_kind in ("recovery", "technique"):
        return "technique"
    if current_kind in HARD and not easy_only:
        return HARD_EQUIV[sport]
    if current_kind == "long" and "long" in VALID_KINDS.get(sport, set()):
        return "long"
    if current_kind == "recovery" and "recovery" in VALID_KINDS.get(sport, set()):
        return "recovery"
    return EASY_EQUIV[sport]


def _snapshot(w: Workout) -> dict:
    snap = {f: getattr(w, f) for f in _FIELDS}
    snap["scheduled_date"] = w.scheduled_date.isoformat()
    snap["workout_type"] = w.workout_type.value if w.workout_type else None
    tz = dict(w.target_zones or {})
    snap["target_zones"] = {k: v for k, v in tz.items() if k not in _CHANGE_KEYS}
    return snap


# Bookkeeping keys that describe changes rather than the session itself.
_CHANGE_KEYS = ("original", "pre_checkin", "changed_by", "reason", "skipped", "swapped_with", "content_edited")


def apply_change(
    w: Workout,
    inp: PlanInputs,
    *,
    by: str,  # "athlete" | "checkin"
    reason: Optional[str] = None,
    sport: Optional[str] = None,
    kind: Optional[str] = None,
    minutes: Optional[int] = None,
    new_date: Optional[date] = None,
    slot: Optional[str] = None,
    skipped: Optional[bool] = None,
) -> None:
    tz = dict(w.target_zones or {})
    if by == "checkin" and "pre_checkin" not in tz:
        # Remember the state just before the check-in (which may include the
        # athlete's own edits) so undoing the check-in keeps those edits.
        tz["pre_checkin"] = {**_snapshot(w), "target_zones": {k: v for k, v in tz.items() if k != "pre_checkin"}}
    if "original" not in tz:
        tz["original"] = _snapshot(w)
    if by == "athlete" and (sport is not None or kind is not None or minutes is not None or skipped):
        tz["content_edited"] = True

    if new_date is not None:
        w.scheduled_date = new_date
    if slot is not None:
        tz["slot"] = slot
    if skipped is not None:
        tz["skipped"] = skipped

    if sport is not None or kind is not None or minutes is not None:
        sport = sport or w.sport_type
        kind = kind or kind_for(sport, kind_of(w))
        if kind not in IF:
            kind = EASY_EQUIV.get(sport, "endurance")
        minutes = int(minutes if minutes is not None else (w.planned_duration_minutes or 30))
        name, desc = describe(sport, kind, minutes, inp, tz.get("focus"))
        w.sport_type = sport
        w.workout_type = WorkoutType(WORKOUT_TYPE[kind])
        w.name = name
        w.description = desc
        w.planned_duration_minutes = minutes
        w.planned_tss = session_load(minutes, kind)
        if sport != (tz["original"]["sport_type"]):
            w.planned_distance_km = None
        tz["kind"] = kind
        tz["intensity"] = ZONE_LABEL[kind]

    tz["changed_by"] = by
    if reason:
        tz["reason"] = reason
    w.target_zones = tz  # reassign so the JSON change is saved


def _put_back(w: Workout, snap: dict) -> None:
    w.scheduled_date = date.fromisoformat(snap["scheduled_date"])
    w.sport_type = snap["sport_type"]
    w.workout_type = WorkoutType(snap["workout_type"]) if snap["workout_type"] else None
    for f in ("name", "description", "planned_duration_minutes", "planned_distance_km", "planned_tss"):
        setattr(w, f, snap[f])
    w.target_zones = dict(snap["target_zones"])


def undo_checkin(w: Workout) -> bool:
    """Revert only a check-in adjustment, keeping the athlete's own edits."""
    pre = (w.target_zones or {}).get("pre_checkin")
    if not pre:
        return False
    _put_back(w, pre)
    return True


def restore(w: Workout) -> bool:
    """Put the session back exactly as planned. Returns False if it was never changed."""
    tz = dict(w.target_zones or {})
    orig = tz.get("original")
    if not orig:
        return False
    _put_back(w, orig)
    return True


def serialize(w: Workout) -> dict:
    tz = w.target_zones or {}
    skipped = bool(tz.get("skipped"))
    orig = tz.get("original")
    return {
        "id": str(w.id),
        "date": w.scheduled_date.isoformat(),
        "slot": tz.get("slot", "main"),
        "sport": w.sport_type,
        "kind": tz.get("kind"),
        "name": w.name,
        "intensity": tz.get("intensity"),
        "duration_min": w.planned_duration_minutes,
        "distance_m": w.planned_distance_km * 1000 if w.planned_distance_km else None,
        # A skipped session no longer counts toward the week's load.
        "load": 0 if skipped else w.planned_tss,
        "description": w.description,
        "skipped": skipped,
        "changed_by": tz.get("changed_by") if orig else None,
        "change_reason": tz.get("reason") if orig else None,
        "original": {
            "date": orig["scheduled_date"], "sport": orig["sport_type"], "name": orig["name"],
            "duration_min": orig["planned_duration_minutes"],
        } if orig else None,
    }
