"""Adjust today's planned sessions from the athlete's daily check-in.

Rule-based on purpose: predictable, works without the AI, and conservative
for anything medical. The rules and their sources live in
app.services.health_rules (CHECKIN_RULES), most protective first; the first
matching rule per session wins.

The athlete stays in control: changed sessions keep their original and show
an Undo, the athlete's own changes to a session are never overridden, and
sessions already done today are left alone.
"""
from dataclasses import dataclass
from typing import Optional

from app.models.training import Workout
from app.services import session_edits
from app.services.health_rules import CHECKIN_RULES, HARD_KINDS, Action, CheckinRule
from app.services.plan_generator import TRI, PlanInputs


@dataclass
class CheckInSignals:
    notes: str = ""
    soreness: Optional[int] = None  # 1-5
    energy: Optional[int] = None  # 1-5
    sleep_quality: Optional[int] = None  # 1-5
    has_type1_diabetes: bool = False


@dataclass
class Adjustment:
    session_id: str
    before: str
    after: str
    reason: str


def rule_applies(rule: CheckinRule, s: CheckInSignals) -> bool:
    if rule.needs_condition == "type1_diabetes" and not s.has_type1_diabetes:
        return False
    if s.notes and any(p.search(s.notes) for p in rule.patterns):
        return True
    if rule.min_soreness is not None and (s.soreness or 0) >= rule.min_soreness:
        return True
    if rule.key == "run_down":
        return (s.energy or 5) <= 2 or (s.sleep_quality or 5) <= 1
    return False


def action_for(rule: CheckinRule, sport: str, kind: str) -> Optional[Action]:
    if sport in rule.actions:
        return rule.actions[sport]
    if kind in HARD_KINDS and "hard" in rule.actions:
        return rule.actions["hard"]
    return rule.actions.get("*")


def _resolve_sport(target: Optional[str], goal: str) -> Optional[str]:
    if target == "LOW_IMPACT":
        return "Swim" if goal in TRI else "Cross"
    if target == "BIKE_OR_CROSS":
        return "Bike" if goal in TRI else "Cross"
    return target


def adjust_sessions(
    workouts: list[Workout], signals: CheckInSignals, inp: PlanInputs, done_sports: set[str],
) -> tuple[list[Adjustment], list[str], list[dict]]:
    """Apply the rules to one day's sessions. Returns (changes, advice, sources)."""
    # Re-saving a check-in replaces earlier check-in changes rather than stacking them.
    for w in workouts:
        if (w.target_zones or {}).get("changed_by") == "checkin":
            session_edits.undo_checkin(w)

    matched = [r for r in CHECKIN_RULES if rule_applies(r, signals)]
    advice = list(dict.fromkeys(r.advice for r in matched if r.advice))
    sources = list({s["url"]: s for r in matched for s in r.sources}.values())
    changes: list[Adjustment] = []
    for w in workouts:
        tz = w.target_zones or {}
        # The athlete's own changes to what a session is win; a pure move
        # (new day) doesn't, since pain on the new day still matters.
        if tz.get("content_edited") or tz.get("skipped") or w.sport_type in done_sports or w.sport_type == "Race":
            continue
        kind = session_edits.kind_of(w)
        for rule in matched:
            action = action_for(rule, w.sport_type, kind)
            if action is None:
                continue
            target = _resolve_sport(action.to_sport, inp.goal)
            if not action.rest and target in (None, w.sport_type) and not action.easy and action.scale == 1.0:
                continue  # rule says "leave this sport alone"
            before = f"{w.name} ({w.planned_duration_minutes} min)"
            if action.rest:
                session_edits.apply_change(w, inp, by="checkin", reason=rule.reason, skipped=True)
                after = "Rest"
            else:
                sport = target or w.sport_type
                new_kind = session_edits.kind_for(sport, kind, easy_only=action.easy)
                minutes = max(15, int(5 * round((w.planned_duration_minutes or 30) * action.scale / 5)))
                session_edits.apply_change(w, inp, by="checkin", reason=rule.reason, sport=sport, kind=new_kind, minutes=minutes)
                after = f"{w.name} ({w.planned_duration_minutes} min)"
            changes.append(Adjustment(str(w.id), before, after, rule.reason))
            break
    return changes, advice, sources
