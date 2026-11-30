import uuid
from datetime import date

import pytest

from app.models.training import Workout, WorkoutType
from app.services import session_edits
from app.services.checkin_adjust import CheckInSignals, adjust_sessions
from app.services.plan_generator import PlanInputs

DAY = date(2026, 12, 2)
INP = PlanInputs(week_start=date(2026, 11, 30), goal="half_iron", race_date=date(2027, 4, 4), ftp_watts=150)


def session(sport="Run", kind="tempo", minutes=45, slot="main"):
    return Workout(
        id=uuid.uuid4(), scheduled_date=DAY, sport_type=sport, workout_type=WorkoutType(session_edits.WORKOUT_TYPE[kind]),
        name=f"{sport} {kind}", description="planned", planned_duration_minutes=minutes, planned_tss=50,
        target_zones={"slot": slot, "kind": kind, "intensity": "Zone 3"},
    )


def run(notes="", **kw):
    w = session(**{k: kw.pop(k) for k in list(kw) if k in ("sport", "kind", "minutes", "slot")})
    changes, advice, _sources = adjust_sessions([w], CheckInSignals(notes=notes, **kw), INP, done_sports=set())
    return w, changes, advice


def test_arthritis_ankle_pain_swaps_run_for_easy_swim():
    w, changes, advice = run("my arthritis is making my ankle hurt")
    assert w.sport_type == "Swim" and session_edits.kind_of(w) == "endurance"
    assert changes and "lower-body pain" in changes[0].reason
    assert advice


@pytest.mark.parametrize("notes", ["knees are sore", "sore achilles today", "shin splints flaring up", "pain in my left foot"])
def test_lower_body_pain_phrasings(notes):
    w, changes, _ = run(notes)
    assert w.sport_type == "Swim"


def test_pain_word_far_from_body_part_does_not_trigger():
    w, changes, _ = run("my ankle felt great, but work is a pain")
    assert w.sport_type == "Run" and not changes


def test_lower_body_pain_turns_strength_into_mobility():
    w, _, _ = run("hip is aching", sport="Strength", kind="strength", minutes=35)
    assert w.sport_type == "Mobility"


def test_shoulder_pain_moves_swim_to_bike():
    w, _, _ = run("shoulder hurts", sport="Swim", kind="intervals")
    assert w.sport_type == "Bike" and session_edits.kind_of(w) in session_edits.EASY


def test_illness_means_rest():
    w, changes, advice = run("I think I have the flu")
    assert (w.target_zones or {}).get("skipped") and changes[0].after == "Rest"


def test_red_flag_rests_and_tells_to_seek_care():
    w, _, advice = run("had some chest pain on the stairs")
    assert w.target_zones.get("skipped") and any("emergency" in a for a in advice)


def test_severe_pain_becomes_mobility():
    w, _, _ = run("ankle is swollen")
    assert w.sport_type == "Mobility"


def test_low_energy_eases_hard_session_without_changing_sport():
    w, _, _ = run(energy=2)
    assert w.sport_type == "Run" and session_edits.kind_of(w) in session_edits.EASY and w.planned_duration_minutes < 45


def test_t1d_low_only_applies_with_t1d():
    w, changes, _ = run("low blood sugar overnight", has_type1_diabetes=False)
    assert not changes
    w, changes, _ = run("low blood sugar overnight", has_type1_diabetes=True)
    assert changes and w.planned_duration_minutes < 45


def test_athlete_edits_and_done_sessions_are_left_alone():
    w = session()
    session_edits.apply_change(w, INP, by="athlete", minutes=60)
    changes, _, _ = adjust_sessions([w], CheckInSignals(notes="ankle hurts"), INP, set())
    assert not changes and w.sport_type == "Run"
    w2 = session()
    changes, _, _ = adjust_sessions([w2], CheckInSignals(notes="ankle hurts"), INP, done_sports={"Run"})
    assert not changes


def test_resaving_checkin_replaces_rather_than_stacks():
    w = session()
    adjust_sessions([w], CheckInSignals(energy=2), INP, set())
    first = w.planned_duration_minutes
    adjust_sessions([w], CheckInSignals(energy=2), INP, set())
    assert w.planned_duration_minutes == first
    adjust_sessions([w], CheckInSignals(), INP, set())  # check-in now fine -> back to plan
    assert w.planned_duration_minutes == 45 and w.sport_type == "Run"


def test_restore_returns_exact_original():
    w = session()
    session_edits.apply_change(w, INP, by="athlete", sport="Bike", minutes=60, new_date=date(2026, 12, 4))
    assert w.sport_type == "Bike" and w.target_zones["original"]["sport_type"] == "Run"
    assert session_edits.restore(w)
    assert (w.sport_type, w.planned_duration_minutes, w.scheduled_date, w.name) == ("Run", 45, DAY, "Run tempo")
    assert "original" not in w.target_zones


def test_moved_session_still_gets_pain_swap_and_undo_keeps_the_move():
    w = session()
    moved_to = date(2026, 12, 3)
    session_edits.apply_change(w, INP, by="athlete", new_date=moved_to)
    changes, _, _ = adjust_sessions([w], CheckInSignals(notes="ankle hurts"), INP, set())
    assert changes and w.sport_type == "Swim" and w.scheduled_date == moved_to
    assert session_edits.undo_checkin(w)
    assert (w.sport_type, w.scheduled_date, w.target_zones["changed_by"]) == ("Run", moved_to, "athlete")
    assert session_edits.restore(w) and w.scheduled_date == DAY  # full undo still goes back to the plan


# --- knowledge-base rules (app.services.health_rules) ---------------------------------

def sources_for(notes, **kw):
    w = session(**{k: kw.pop(k) for k in list(kw) if k in ("sport", "kind", "minutes")})
    return w, adjust_sessions([w], CheckInSignals(notes=notes, **kw), INP, set())


def test_possible_fracture_means_rest_and_see_provider():
    w, (changes, advice, sources) = sources_for("rolled my ankle and can't put weight on it")
    assert w.target_zones["skipped"] and any("provider" in a for a in advice)
    assert any("niams" in s["url"] for s in sources)


def test_concussion_rests_without_inventing_a_protocol():
    w, (changes, advice, _) = sources_for("I hit my head yesterday")
    assert w.target_zones["skipped"] and any("cleared" in a for a in advice)


def test_bike_crash_is_not_read_as_post_exertional_crash():
    w, (changes, _, _) = sources_for("crashed my bike but feel fine")
    assert not changes


def test_crash_after_effort_is_pem():
    w, (changes, advice, _) = sources_for("totally crashed after yesterday's long ride")
    assert w.sport_type == "Mobility" and any("energy envelope" in a for a in advice)


def test_flare_goes_low_impact_and_shorter():
    w, (changes, advice, sources) = sources_for("RA flare this morning")
    assert w.sport_type == "Swim" and w.planned_duration_minutes < 45
    assert any("push through" in a for a in advice) and sources


def test_front_of_knee_pain_avoids_cycling_too():
    w, _ = sources_for("pain under my kneecap", sport="Bike", kind="sweetspot")
    assert w.sport_type == "Swim"


def test_shin_splints_swap_running():
    w, (changes, _, _) = sources_for("shin splints are back")
    assert w.sport_type == "Swim" and "shin" in changes[0].reason


def test_period_symptoms_only_ease_hard_work_and_cite_limited_evidence():
    w, (changes, advice, sources) = sources_for("period cramps today")
    assert w.sport_type == "Run" and session_edits.kind_of(w) in session_edits.EASY
    assert any("isn't enough evidence" in a for a in advice)
    easy, (changes, _, _) = sources_for("period cramps today", kind="endurance")
    assert not changes  # easy sessions are left as planned


def test_muscle_cramp_is_not_period():
    w, (changes, advice, _) = sources_for("calf cramp at night")
    assert not any("period" in a for a in advice)


def test_emergency_beats_everything():
    w, (changes, advice, _) = sources_for("shin splints and some chest pressure")
    assert w.target_zones["skipped"] and any("911" in a for a in advice)


def test_every_rule_with_advice_cites_a_source_or_is_general_safety():
    from app.services.health_rules import CHECKIN_RULES
    unsourced = {r.key for r in CHECKIN_RULES if not r.sources}
    assert unsourced <= {"t1d_low", "back_pain"}
