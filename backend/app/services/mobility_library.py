"""Mobility exercise library and personalized routines.

Each drill is tagged by body area and by demands that matter for safety
(spinal flexion, twisting, deep loaded squats, getting on the floor,
balance). Routines are built per athlete from:

- the routine's focus (hips, spine & shoulders, full body, lower legs, recovery);
- their sport goal (runners: hips, hamstrings, calves; swimmers/triathletes:
  shoulders and upper back too; gym: hips, shoulders, ankles);
- body areas named in their injury notes (gentle, clinician-designed drills
  for that area go first);
- conditions: osteoporosis/bone loss excludes forward bending and twisting
  and adds spine-friendly extension drills (Bone Health & Osteoporosis
  Foundation); arthritis drops deep loaded squats;
- age: 65+ adds supported balance work (ACSM neuromotor recommendation).

Doses: each drill keeps its source's dose. ACSM recommends about 60 seconds
of total stretching per muscle group, at least 2 days a week (Garber et al.
2011). How-to text is paraphrased. Clinical programs (OrthoInfo) say exercise
should not hurt; check with a doctor or physical therapist when unsure.

Sources the user supplied: Nike, Built With Science, BarBend (Adidas couldn't
be read). Added clinical sources: AAOS OrthoInfo conditioning programs, NHS,
Bone Health & Osteoporosis Foundation, ACSM position stand. AAOS shoulder
program (404) and NIA (couldn't be read) are not used.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

SOURCES = {
    "nike": {"name": "Nike: Hip mobility exercises (physical therapists André Williams, DPT, and Carol Mack, DPT)",
             "url": "https://www.nike.com/a/hip-mobility-exercises-stretches"},
    "bws": {"name": "Built With Science: Full body mobility routine (joint-by-joint approach)",
            "url": "https://builtwithscience.com/fitness-tips/full-body-mobility-routine/"},
    "barbend": {"name": "BarBend: The 12 best mobility exercises (reviewed by Bo Babenko, DPT)",
                "url": "https://barbend.com/best-mobility-exercises/"},
    "aaos_hip": {"name": "AAOS OrthoInfo: Hip conditioning program", "url": "https://www.orthoinfo.org/en/recovery/hip-conditioning-program/"},
    "aaos_knee": {"name": "AAOS OrthoInfo: Knee conditioning program", "url": "https://www.orthoinfo.org/en/recovery/knee-conditioning-program/"},
    "aaos_ankle": {"name": "AAOS OrthoInfo: Foot and ankle conditioning program", "url": "https://www.orthoinfo.org/en/recovery/foot-and-ankle-conditioning-program/"},
    "aaos_spine": {"name": "AAOS OrthoInfo: Spine conditioning program", "url": "https://www.orthoinfo.org/en/recovery/spine-conditioning-program/"},
    "nhs": {"name": "NHS: Flexibility exercises", "url": "https://www.nhs.uk/live-well/exercise/flexibility-exercises/"},
    "bhof": {"name": "Bone Health & Osteoporosis Foundation: Protecting your spine",
             "url": "https://www.bonehealthandosteoporosis.org/patients/fracturesfall-prevention/exercisesafe-movement/protecting-your-spine/"},
    "acsm": {"name": "ACSM position stand: Garber et al. (2011), Med Sci Sports Exerc", "url": "https://pubmed.ncbi.nlm.nih.gov/21694556/"},
}
# Kept for existing imports.
MOBILITY_SOURCES = [SOURCES["nike"], SOURCES["bws"], SOURCES["barbend"]]

# Demand flags
FLEX = "spinal_flexion"  # rounding / bending the spine forward
TWIST = "twist"
DEEP = "deep_loaded_squat"
FLOOR = "floor"
BALANCE = "balance"


@dataclass(frozen=True)
class Drill:
    name: str
    areas: frozenset
    dose: str
    how: str
    source: str
    flags: frozenset = frozenset()
    gentle: bool = False  # suitable for injured areas / recovery days


def d(name, areas, dose, how, source, flags=(), gentle=False):
    return Drill(name, frozenset(areas.split()), dose, how, source, frozenset(flags), gentle)


DRILLS: dict[str, Drill] = {
    # --- hips -------------------------------------------------------------------------
    "hip_airplane": d("Hip airplane", "hips glutes", "5–10 reps per side, 5 s hold each way",
                      "On one leg, hinge forward and rotate your hips toward, then away from, the standing leg. Hold a wall for balance.",
                      "nike", (BALANCE,)),
    "nine_ninety": d("90/90 hip switches", "hips", "2 × 8 per side",
                     "Sit with both knees bent to 90°; slowly rotate both knees to the other side, chest tall. Use your hands for support at first.",
                     "barbend", (FLOOR,)),
    "nine_ninety_stretch": d("90/90 hip stretch", "hips glutes", "5–10 reps per side, 5–10 s hold",
                             "In the 90/90 position, hinge forward over the front leg with a flat back. A yoga block helps if the floor is far.",
                             "nike", (FLOOR,)),
    "spiderman_lunge": d("Spiderman lunge", "hips hip_flexors", "5–10 reps per side, 3–5 s hold",
                         "From a plank, step one foot outside the same-side hand, hold, return, and switch.", "nike", (FLOOR,)),
    "lateral_lunge": d("Lateral lunge", "hips adductors", "10 total reps, 5 s hold",
                       "Step wide to one side, bend that knee with the other leg straight, then push back up.", "nike"),
    "childs_pose": d("Child's pose", "hips low_back", "hold 10+ s, a few rounds",
                     "Kneel, sit back on your heels and reach your arms forward; widen your knees to go deeper.", "nike", (FLEX, FLOOR), True),
    "it_band": d("Standing IT band stretch", "hips outer_thigh", "hold 30 s per side, 4 times",
                 "Stand side-on to a wall, cross the near leg behind the other and lean your hip toward the wall without twisting.",
                 "aaos_hip", (), True),
    "knee_to_chest": d("Knee to chest", "hips glutes low_back", "hold 30 s, relax 30 s, 4 times",
                       "Lying on your back, pull one knee toward your chest, then both, keeping your low back on the floor.",
                       "aaos_hip", (FLEX, FLOOR), True),
    "seated_rotation": d("Seated rotation stretch", "hips glutes spine", "hold 30 s per side, 4 times",
                         "Sitting with legs straight, cross one leg over and turn toward the bent knee, sit bones staying down.",
                         "aaos_hip", (TWIST, FLOOR), True),
    # --- hamstrings, quads ------------------------------------------------------------
    "hamstring_supine": d("Supine hamstring stretch", "hamstrings", "hold 30–60 s, 2–3 times per leg",
                          "On your back, lift one straight leg (a towel around the thigh helps) until you feel the back of the thigh; don't pull on the knee.",
                          "aaos_knee", (FLOOR,), True),
    "quad_stretch": d("Standing quad stretch", "quads hip_flexors", "hold 30–60 s, 2–3 times per leg",
                      "Holding a chair or wall, bend one knee and draw the heel toward your buttock without arching your back.",
                      "aaos_knee", (), True),
    "leg_raise": d("Single-leg supine leg raise", "hamstrings hip_flexors", "2 × 10 per side",
                   "Lying on your back, lift one straight leg until you feel the hamstring, then lower it slowly.", "barbend", (FLOOR,)),
    "nerve_floss": d("Sciatic nerve floss", "hamstrings low_back", "2 × 5 per side",
                     "Front heel down, toes up, hinge forward with straight knees and sweep your arms forward. Stop and see a doctor for severe tingling or numbness.",
                     "barbend", (FLEX,)),
    "side_straddle": d("Modified seated side straddle", "hamstrings low_back", "hold 30 s per side, a few times",
                       "Sitting with one leg out to the side, bend from the hips toward the straight leg.", "aaos_spine", (FLEX, FLOOR)),
    # --- calves, ankles, feet ---------------------------------------------------------
    "heel_cord": d("Calf (heel cord) stretch", "calves ankles", "hold 30 s, relax 30 s, 2–4 times per leg",
                   "Facing a wall, back leg straight with the heel down, press your hips forward.", "aaos_knee", (), True),
    "heel_cord_bent": d("Bent-knee calf stretch", "calves ankles achilles", "hold 30 s, relax 30 s, 2–4 times per leg",
                        "As the calf stretch, but bend the back knee to reach the lower calf and Achilles.", "aaos_ankle", (), True),
    "ankle_alphabet": d("Ankle alphabet", "ankles feet", "2 rounds per foot",
                        "Seated with your foot off the floor, trace the alphabet in the air with your big toe using small movements.",
                        "aaos_ankle", (), True),
    "foot_roll": d("Foot roll", "feet", "2 minutes per foot",
                   "Seated, roll a golf ball, tennis ball or frozen water bottle under your arch.", "aaos_ankle", (), True),
    "ankle_mob": d("Bench ankle mobilization", "ankles calves", "5–10 reps per leg, 2 sets",
                   "Foot on a step or bench, drive your knee forward over your toes with the heel down; hold a few seconds.", "bws"),
    "cossack": d("Cossack squat", "adductors hips ankles", "2 × 6 per side",
                 "From a wide stance, squat to one side while the other leg stays straight; go only as deep as is comfortable.",
                 "barbend", (DEEP,)),
    "goblet_rock": d("Goblet squat rock", "hips ankles", "30–60 s",
                     "Holding a light weight (or nothing) at your chest, sit into a deep squat and rock gently side to side.", "bws", (DEEP,)),
    # --- spine, neck, shoulders ---------------------------------------------------------
    "cat_cow": d("Cat-cow", "spine thoracic", "6 reps each way",
                 "On hands and knees (or seated), slowly round then arch your mid and upper back.", "bws", (FLEX,), True),
    "thoracic_extension": d("Thoracic extensions", "thoracic shoulders", "5–10 reps, 2 sets",
                            "Elbows on a couch or bench, hands together; sit your hips back and let your chest drop toward the floor, hold a few seconds.",
                            "bws"),
    "thoracic_roll": d("Thoracic foam rolling", "thoracic", "3 rounds of 30 s",
                       "Lie on a foam roller under your mid back and roll slowly over tight spots while breathing.", "barbend", (FLOOR,)),
    "towel_stretch": d("Towel shoulder stretch", "shoulders", "5–10 reps per arm, 2 sets",
                       "Hold a towel behind your back, one hand over the shoulder and one low; gently pull with one arm while reaching with the other.",
                       "bws"),
    "shoulder_car": d("Shoulder CARs", "shoulders", "2 × 5 per side",
                      "Half-kneeling beside a wall, slowly circle a straight arm up, overhead and behind you in a smooth arc.", "barbend"),
    "croc_breathing": d("Crocodile breathing", "breathing spine", "3 minutes",
                        "Lie face down, forehead on your hands; breathe slowly into your belly, back and sides.", "barbend", (FLOOR,), True),
    "neck_rotation": d("Neck rotation", "neck", "3 per side, 5 s hold",
                       "Sitting tall, shoulders down, turn your head toward one shoulder as far as is comfortable.", "nhs", (), True),
    "neck_stretch": d("Neck side stretch", "neck", "5 s hold, 3 per side",
                      "Sitting, hold one shoulder down and gently tilt your head the other way.", "nhs", (), True),
    "side_bend": d("Standing side bend", "spine low_back", "2 s hold, 3 per side",
                   "Feet hip-width apart, slide one hand down your side as far as is comfortable.", "nhs", (), True),
    "kneeling_back": d("Kneeling back extension", "low_back spine", "10 reps, 5 s hold each way",
                       "On hands and knees, rock forward with a rounded back, then sit back toward your heels with arms long.",
                       "aaos_spine", (FLEX, FLOOR), True),
    "head_press": d("Head presses", "neck spine", "5 reps of 3–4 s, several times a day",
                    "Sitting with your back supported, glide your head straight back with your chin level.", "bhof", (), True),
    "standing_back_bend": d("Standing back bend", "spine low_back", "5 reps, hold a slow count of 5",
                            "Feet shoulder-width apart with your buttocks against a counter, hands at your waist; pinch shoulder blades and lean back slightly.",
                            "bhof", (), True),
}

# Focus -> (title, minutes, areas in priority order)
FOCUS: dict[str, tuple[str, int, list[str]]] = {
    "hips": ("Hip mobility", 20, ["hips", "hip_flexors", "glutes", "adductors", "hamstrings"]),
    "upper": ("Spine & shoulder mobility", 15, ["thoracic", "shoulders", "spine", "neck", "breathing"]),
    "full": ("Full-body mobility (joint by joint)", 25, ["shoulders", "thoracic", "hips", "ankles", "hamstrings"]),
    "lower": ("Ankles, calves & hamstrings", 20, ["ankles", "calves", "hamstrings", "quads", "adductors", "feet"]),
    "recovery": ("Easy recovery flow", 15, ["breathing", "spine", "hips", "calves", "neck"]),
}

# Areas a sport needs most (boosted in every routine).
SPORT_AREAS = {
    "tri": ["shoulders", "thoracic", "hips", "hip_flexors", "calves", "hamstrings"],
    "run": ["hips", "hip_flexors", "calves", "ankles", "hamstrings", "quads"],
    "gym": ["hips", "shoulders", "thoracic", "ankles"],
}
TRI = {"sprint", "olympic", "half_iron", "full_iron"}
RUN = {"five_k", "ten_k", "half_marathon", "marathon", "ultramarathon"}

# Body areas named in injury notes -> library areas.
INJURY_AREAS = [
    (r"\bhip|glute|piriformis|it band|itb", ["hips", "outer_thigh", "glutes"]),
    (r"\bknee|patell|quad", ["quads", "hamstrings", "calves"]),
    (r"hamstring", ["hamstrings"]),
    (r"ankle|achilles|calf|calves|shin", ["calves", "ankles", "achilles"]),
    (r"\bfoot|feet|plantar|arch|heel", ["feet", "calves"]),
    (r"\bback\b|lumbar|spine|sciatic", ["low_back", "spine"]),
    (r"\bneck\b", ["neck"]),
    (r"shoulder|rotator", ["shoulders", "thoracic"]),
]
OSTEOPOROSIS = re.compile(r"osteopor\w*|osteopeni\w*|bone loss|low bone density", re.I)
ARTHRITIS = re.compile(r"arthritis", re.I)

SAFETY = "Move slowly and stay pain-free; skip any drill that hurts and don't force the end range."


@dataclass
class Needs:
    sport_areas: list[str] = field(default_factory=list)
    injury_areas: list[str] = field(default_factory=list)
    exclude: set[str] = field(default_factory=set)
    add_balance: bool = False
    spine_safe: bool = False
    notes: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


def needs_for(goal: str, injuries: str = "", conditions: str = "", age: Optional[int] = None) -> Needs:
    n = Needs()
    family = "tri" if goal in TRI else "run" if goal in RUN or goal == "other" else "gym" if goal == "gym" else None
    if family:
        n.sport_areas = SPORT_AREAS[family]
        label = {"tri": "swim, bike and run", "run": "running", "gym": "lifting"}[family]
        n.notes.append(f"Drills emphasise the areas {label} relies on most.")
    text = f"{injuries} {conditions}"
    for pattern, areas in INJURY_AREAS:
        if injuries and re.search(pattern, injuries, re.I):
            n.injury_areas += [a for a in areas if a not in n.injury_areas]
    if n.injury_areas:
        n.notes.append("Gentle, clinician-designed stretches for the areas in your injury notes come first. "
                       "They should never hurt; follow your clinician's plan for a recent injury.")
        n.sources += ["aaos_hip", "aaos_knee", "aaos_ankle", "aaos_spine"]
    if OSTEOPOROSIS.search(text):
        n.exclude |= {FLEX, TWIST}
        n.spine_safe = True
        n.notes.append("For bone health, routines skip forward bending and twisting and add spine-friendly "
                       "extension drills.")
        n.sources.append("bhof")
    if ARTHRITIS.search(text):
        n.exclude.add(DEEP)
        n.notes.append("With arthritis, deep loaded squats are left out; keep every drill in a pain-free range.")
    if age and age >= 65:
        n.add_balance = True
        n.notes.append("Supported balance work is included (hold a wall or counter).")
        n.sources.append("acsm")
    return n


def _pick(focus: str, needs: Needs, count: int) -> list[str]:
    _, _, focus_areas = FOCUS.get(focus, FOCUS["full"])
    allowed = {k: dr for k, dr in DRILLS.items() if not (dr.flags & needs.exclude)}
    if focus == "recovery":
        allowed = {k: dr for k, dr in allowed.items() if dr.gentle}
    chosen: list[str] = []

    def take(area: str, gentle_first: bool = False) -> None:
        options = [k for k, dr in allowed.items() if area in dr.areas and k not in chosen]
        if gentle_first:
            options.sort(key=lambda k: not allowed[k].gentle)
        if options:
            chosen.append(options[0])

    if needs.spine_safe and focus in ("upper", "full", "recovery"):
        for k in ("head_press", "standing_back_bend"):
            if k in allowed and k not in chosen:
                chosen.append(k)
    for area in needs.injury_areas[:2]:
        take(area, gentle_first=True)
    # The sport's key areas within this focus come before the rest of the focus.
    boosted = [a for a in needs.sport_areas if a in focus_areas] if focus != "full" else needs.sport_areas
    for area in boosted[:3]:
        take(area)
    for area in focus_areas:
        if len(chosen) >= count:
            break
        take(area)
    if needs.add_balance and BALANCE not in needs.exclude and "hip_airplane" in allowed and "hip_airplane" not in chosen:
        chosen.append("hip_airplane")
    return chosen[:count + (1 if needs.add_balance else 0)]


def routine(focus: str, needs: Optional[Needs] = None) -> tuple[str, int, str, list[dict]]:
    """(title, minutes, description, sources) for one personalized routine."""
    needs = needs or Needs()
    title, minutes, _ = FOCUS.get(focus, FOCUS["full"])
    keys = _pick(focus, needs, count=max(4, minutes // 4))
    lines = [f"• {DRILLS[k].name} ({DRILLS[k].dose}): {DRILLS[k].how}" for k in keys]
    used = {DRILLS[k].source for k in keys} | set(needs.sources if needs.injury_areas or needs.spine_safe else [])
    return title, minutes, "\n".join(lines + [SAFETY]), [SOURCES[s] for s in SOURCES if s in used]


# Simple accessors kept for callers without athlete context.
def routine_text(focus: str, needs: Optional[Needs] = None) -> str:
    return routine(focus, needs)[2]


def routine_title(focus: str) -> str:
    return FOCUS.get(focus, FOCUS["full"])[0]


def routine_minutes(focus: str) -> int:
    return FOCUS.get(focus, FOCUS["full"])[1]
