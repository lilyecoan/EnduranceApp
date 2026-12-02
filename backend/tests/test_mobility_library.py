from app.services.mobility_library import DEEP, DRILLS, FLEX, FOCUS, TWIST, needs_for, routine


def drills_in(text):
    names = {d.name: k for k, d in DRILLS.items()}
    return [names[line[2:].split(" (")[0]] for line in text.splitlines() if line.startswith("•") and line[2:].split(" (")[0] in names] or [
        k for k, d in DRILLS.items() if f"• {d.name} (" in text]


def test_osteoporosis_never_gets_forward_bending_or_twisting():
    needs = needs_for("mobility", conditions="osteoporosis", age=70)
    for focus in FOCUS:
        _, _, text, sources = routine(focus, needs)
        for k in drills_in(text):
            assert not (DRILLS[k].flags & {FLEX, TWIST}), (focus, k)
    _, _, text, sources = routine("upper", needs)
    assert "Head presses" in text and any("bonehealth" in s["url"] for s in sources)


def test_injury_area_drills_come_first_and_are_gentle():
    _, _, text, _ = routine("hips", needs_for("marathon", injuries="achilles tendinitis"))
    first = drills_in(text)[0]
    assert "calves" in DRILLS[first].areas and DRILLS[first].gentle


def test_arthritis_drops_deep_loaded_squats():
    needs = needs_for("mobility", conditions="knee arthritis")
    for focus in FOCUS:
        assert not any(DRILLS[k].flags & {DEEP} for k in drills_in(routine(focus, needs)[2]))


def test_older_athletes_get_supported_balance_work():
    assert "Hip airplane" in routine("lower", needs_for("mobility", age=70))[2]
    assert needs_for("mobility", age=40).add_balance is False


def test_triathlete_upper_routine_includes_shoulder_work():
    text = routine("upper", needs_for("half_iron"))[2]
    assert any("shoulders" in DRILLS[k].areas for k in drills_in(text))


def test_recovery_routines_use_only_gentle_drills():
    for needs in (needs_for("general"), needs_for("marathon", injuries="knee pain")):
        assert all(DRILLS[k].gentle for k in drills_in(routine("recovery", needs)[2]))
