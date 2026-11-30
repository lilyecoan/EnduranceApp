"""Health knowledge base for training adjustments.

Built from the sources in SOURCES (read Nov 30, 2026). Each entry records
what the athlete might say, what to change, safety advice, and which sources
support it. Two consumers:

- CHECKIN_RULES: what to do with today's sessions when a daily check-in
  mentions a symptom (used by app.services.checkin_adjust).
- PROFILE_CONDITIONS: standing changes and notes for the weekly plan when the
  athlete's profile lists a condition (used by app.services.plan_generator).

Principles taken from the sources, not added on top of them:
- Red flags mean stop and get care (Cleveland Clinic, NIAMS, Welltory).
- Acute injuries: rest and first aid, then see a provider; return only after
  rehab. The sources give no return-to-play timelines, so none are invented.
- Autoimmune flares: scale down, don't push through; gentle, low-impact
  movement; most people can safely do moderate exercise (Luo et al. 2024).
- Menstrual cycle: exercise is safe during a period, and there isn't enough
  evidence to change training by cycle phase (Harvard / Apple study;
  Cleveland Clinic says cycle syncing hasn't been studied clinically). So the
  app reacts to symptoms the athlete reports, not to cycle phase.

Gaps the sources leave (so no rules here): concussion return-to-play, numeric
glucose rules for T1D, thyroid heart-rate limits, MS cooling thresholds, IBD
fueling. Mayo Clinic (403) and IU Health (timeout) could not be read.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

# --- sources -------------------------------------------------------------------------

SOURCES: dict[str, dict] = {
    "cc_injuries": {"name": "Cleveland Clinic: Sports Injuries", "url": "https://my.clevelandclinic.org/health/diseases/22093-sports-injuries", "type": "medical"},
    "niams": {"name": "NIAMS (NIH): Sports Injuries", "url": "https://www.niams.nih.gov/health-topics/sports-injuries", "type": "medical"},
    "cc_autoimmune": {"name": "Cleveland Clinic: Autoimmune Diseases", "url": "https://my.clevelandclinic.org/health/diseases/21624-autoimmune-diseases", "type": "medical"},
    "luo2024": {"name": "Luo et al. (2024), exercise in autoimmune disease: 20-year systematic review", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC11117003/", "type": "research"},
    "aii": {"name": "Autoimmune Institute: Exercise and autoimmune disease", "url": "https://www.autoimmuneinstitute.org/articles/exercise-and-autoimmune-disease-evidence-based-low-impact-approaches-3/", "type": "secondary"},
    "welltory": {"name": "Welltory: Exercise and autoimmune disease", "url": "https://welltory.com/blog/exercise-and-autoimmune-disease", "type": "secondary"},
    "harvard_cycle": {"name": "Harvard Chan / Apple Women's Health Study: exercise by cycle phase", "url": "https://hsph.harvard.edu/research/apple-womens-health-study/study-updates/exploring-exercise-habits-by-menstrual-cycle-phase/", "type": "research"},
    "cc_cycle": {"name": "Cleveland Clinic: Cycle syncing", "url": "https://health.clevelandclinic.org/cycle-syncing", "type": "medical"},
    "aaptiv": {"name": "Aaptiv Magazine: Fitness for your age (fitness magazine)", "url": "https://aaptiv.com/magazine/fitness-for-your-age-exercises-examples/", "type": "marketing"},
    "alexandria": {"name": "Alexandria Emergency Hospital blog: exercise-related illness and injuries", "url": "https://www.alexandriaer.com/blogs/common-exercise-related-illness-and-injuries-to-know-as-you-start-your-new-year-fitness-journey/", "type": "marketing"},
    "livmed": {"name": "LIV MED clinic blog: Common adult health concerns", "url": "https://livmeddfw.com/blog/common-adult-health-concerns/", "type": "marketing"},
}


def cite(*keys: str) -> list[dict]:
    return [{"name": SOURCES[k]["name"], "url": SOURCES[k]["url"]} for k in keys]


# --- vocabulary ------------------------------------------------------------------------

PAIN = r"(?:hurt\w*|pain\w*|sore\w*|ache\w*|aching|achy|throb\w*|tender\w*|flare\w*|swollen|swelling|stiff\w*|tweak\w*|strain\w*|sprain\w*|injur\w*|splint\w*|cramp\w*|niggl\w*|inflam\w*)"


def near(part: str) -> re.Pattern:
    """A body part and a pain word within a few words of each other, either order."""
    part = rf"(?:{part})(?:s|es)?"
    return re.compile(rf"\b{part}\b(?:\W+\w+){{0,4}}?\W+{PAIN}|\b{PAIN}(?:\W+\w+){{0,4}}?\W+{part}\b", re.I)


def words(*phrases: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(phrases) + r")\b", re.I)


# --- check-in rules -------------------------------------------------------------------

@dataclass
class Action:
    """What to do with one session. Sports: Swim, Bike, Run, Strength, Cross, Mobility."""
    rest: bool = False
    to_sport: Optional[str] = None  # swap sport (effort is kept unless easy=True)
    easy: bool = False  # hard/long work becomes easy
    scale: float = 1.0  # duration multiplier


@dataclass
class CheckinRule:
    key: str
    label: str
    reason: str  # shown on the changed session
    advice: Optional[str]
    sources: list[dict]
    # Matching: any pattern in the notes, or a custom test on the signals.
    patterns: list[re.Pattern] = field(default_factory=list)
    needs_condition: Optional[str] = None  # profile condition group required (e.g. "autoimmune")
    min_soreness: Optional[int] = None
    # sport -> Action; "*" applies to any sport; "hard" key applies to hard/long kinds of any sport.
    actions: dict[str, Action] = field(default_factory=dict)
    # Decision for tri athletes vs others when swapping away from running.
    low_impact: str = "Swim"


HARD_KINDS = {"tempo", "sweetspot", "intervals", "brick", "long"}

REST_ALL = {"*": Action(rest=True)}
LOWER_IMPACT = {
    "Run": Action(to_sport="LOW_IMPACT", easy=True, scale=0.9),
    "Strength": Action(to_sport="Mobility", scale=0.8),
    "hard": Action(easy=True),
}

CHECKIN_RULES: list[CheckinRule] = [
    CheckinRule(
        "emergency", "Emergency warning signs",
        "You described possible emergency symptoms, so all training is off today.",
        "Chest pain or pressure, fainting, sudden or severe breathlessness, a racing or irregular heartbeat with "
        "symptoms, stroke signs (face drooping, slurred speech, sudden weakness), or a sudden severe headache with "
        "confusion or a stiff neck need emergency care. Call 911 or your local emergency number.",
        cite("cc_autoimmune", "welltory", "livmed"),
        patterns=[words(r"chest (?:pain|pressure|tight\w*)", r"faint\w*", r"passed out", r"near[- ]faint\w*",
                        r"short(?:ness)? of breath", r"can'?t breathe", r"trouble breathing", r"palpitation\w*",
                        r"heart (?:racing|pounding|skipping)", r"irregular heart\w*", r"face droop\w*",
                        r"slurred speech", r"sudden weakness", r"stiff neck", r"worst headache",
                        r"dizz\w* (?:that )?(?:won'?t|will not|doesn'?t) (?:stop|go away)")],
        actions=REST_ALL,
    ),
    CheckinRule(
        "acute_injury", "Possible serious injury",
        "You described signs of a possible fracture, dislocation or severe sprain, so training is off today.",
        "Rest, ice, compression and elevation are first aid only. Not being able to bear weight or move the joint, "
        "a joint or bone that looks out of place, extreme swelling or bruising, or sudden severe pain need a "
        "provider promptly; most acute fractures need an immediate visit.",
        cite("niams", "cc_injuries", "alexandria"),
        patterns=[words(r"can'?t (?:bear|put) (?:any )?weight", r"cannot (?:bear|put) weight", r"can'?t walk",
                        r"can'?t move (?:my|the) \w+", r"out of place", r"popped out", r"dislocat\w*", r"deform\w*",
                        r"broke(?:n)? (?:my )?\w*", r"fractur\w*", r"extreme(?:ly)? (?:swollen|swelling|bruis\w*)",
                        r"sudden(?:ly)? severe pain", r"heard a pop", r"felt a pop", r"snapped")],
        actions=REST_ALL,
    ),
    CheckinRule(
        "concussion", "Head injury",
        "You mentioned a head injury, so training is off today.",
        "Get checked by a provider and cleared before training again. The sources used here don't give a "
        "return-to-sport protocol, so the app won't guess one.",
        cite("cc_injuries"),
        patterns=[words(r"concuss\w*", r"hit my head", r"head injury", r"bumped my head")],
        actions=REST_ALL,
    ),
    CheckinRule(
        "illness", "Feeling unwell",
        "You said you're unwell, so today is a rest day.",
        "Rest until you feel better. A fever over 100.4°F (38°C) that lasts more than a few days, or a cough that "
        "lasts 2–3 weeks, is a reason to see your doctor.",
        cite("livmed"),
        patterns=[words(r"sick", r"ill", r"fever\w*", r"flu", r"covid", r"vomit\w*", r"stomach bug", r"chills",
                        r"infection")],
        actions=REST_ALL,
    ),
    CheckinRule(
        "hot_joint", "Hot, swollen joint",
        "You described a hot or newly swollen joint, so training is off today.",
        "A hot, swollen joint that is hard to move, or new severe joint swelling, is a reason to stop and get "
        "medical advice soon.",
        cite("welltory"),
        patterns=[words(r"hot (?:and )?swollen", r"joint (?:is|feels) hot", r"red (?:and )?swollen")],
        actions=REST_ALL,
    ),
    CheckinRule(
        "pem", "Post-exertional crash",
        "You described a crash after exertion, so today is rest or very gentle movement.",
        "Post-exertional malaise can hit 12–48 hours after effort and last days. Pace within your energy "
        "envelope and avoid boom-and-bust cycles; build back only when you return to baseline.",
        cite("aii", "welltory"),
        # "crashed" alone could mean a bike crash, so only crash-after-effort phrasings count.
        patterns=[words(r"post[- ]exertional", r"pem", r"crash(?:ed|ing)? (?:after|from|since)", r"energy crash",
                        r"wiped out (?:after|from|since)", r"exhausted for days")],
        actions={"Mobility": Action(scale=0.6), "*": Action(to_sport="Mobility", scale=0.5)},
    ),
    CheckinRule(
        "dehydration", "Dehydration signs",
        "You described signs of dehydration, so today's training is short and easy.",
        "Replace fluids through the day. Dizziness, confusion, a headache or dark urine are dehydration signs; "
        "severe dehydration can need medical treatment.",
        cite("alexandria"),
        patterns=[words(r"dehydrat\w*", r"dark (?:urine|pee)", r"light[- ]?headed", r"dizz\w*")],
        actions={"*": Action(easy=True, scale=0.6)},
    ),
    CheckinRule(
        "t1d_low", "Unstable glucose",
        "You reported a low or unstable glucose night, so today's training is shorter and easy.",
        "Check glucose before starting, carry fast carbs, and follow your care team's plan for exercise after a low.",
        [],
        patterns=[words(r"hypo\w*", r"low (?:blood )?(?:sugar|glucose)", r"lows? overnight", r"ketones?", r"dka")],
        needs_condition="type1_diabetes",
        actions={"Strength": Action(), "Mobility": Action(), "*": Action(easy=True, scale=0.75)},
    ),
    CheckinRule(
        "autoimmune_flare", "Flare",
        "You reported a flare, so today is gentle, low-impact and shorter.",
        "During a flare, scale down rather than push through: range-of-motion work, gentle mobility, short flat "
        "walks or water movement, then rebuild once symptoms settle. Rising pain, swelling or next-day symptoms "
        "mean the load was too high.",
        cite("welltory", "aii", "cc_autoimmune"),
        patterns=[words(r"flar\w*")],
        actions={
            "Run": Action(to_sport="LOW_IMPACT", easy=True, scale=0.7),
            "Strength": Action(to_sport="Mobility", scale=0.7),
            "*": Action(easy=True, scale=0.7),
        },
    ),
    CheckinRule(
        "severe_pain", "Severe or sharp pain",
        "You reported severe, sharp or swelling pain, so today is gentle mobility only.",
        "Sharp, localized or constant pain is a stop signal; general soreness is not. Pain that keeps worsening "
        "for days, makes you limp, or comes with swelling should be checked by a clinician.",
        cite("welltory", "cc_injuries"),
        patterns=[words(r"sharp pain", r"stabbing", r"limp\w*", r"swollen", r"swelling", r"numb\w*",
                        r"pain (?:at|on) (?:the )?joint line")],
        min_soreness=5,
        actions={"Mobility": Action(), "*": Action(to_sport="Mobility", scale=0.5)},
    ),
    CheckinRule(
        "stress_fracture", "Shin or stress-fracture pain",
        "You mentioned shin or possible stress-fracture pain, so running is off and other work is easy.",
        "Shin splints and stress fractures come from repeated impact, often when running is new or ramped up too "
        "fast. Bone pain that persists with or without running should be seen by a provider.",
        cite("niams", "cc_injuries"),
        patterns=[words(r"shin ?splints?", r"stress fracture", r"stress reaction"), near(r"shin|tibia")],
        actions=LOWER_IMPACT,
    ),
    CheckinRule(
        "runners_knee", "Front-of-knee pain",
        "You mentioned front-of-knee pain, so running and cycling are swapped for swimming today.",
        "Runner's knee (pain around or under the kneecap) is aggravated by running and also by cycling and hiking. "
        "If it persists, a physical therapist can help.",
        cite("niams", "cc_injuries"),
        patterns=[words(r"runner'?s knee", r"patell\w*", r"kneecap pain", r"front of (?:my )?knee"), near(r"kneecap")],
        actions={"Run": Action(to_sport="Swim", easy=True, scale=0.9), "Bike": Action(to_sport="Swim", easy=True, scale=0.9),
                 "Strength": Action(to_sport="Mobility", scale=0.8)},
    ),
    CheckinRule(
        "achilles", "Achilles or heel pain",
        "You mentioned Achilles or heel pain, so running is swapped for low-impact work today.",
        "Achilles tendinitis (pain and stiffness at the back of the heel, often worse in the morning) is aggravated "
        "by running, jumping and stairs; serious cases can lead to a tear. See a provider if it's worsening.",
        cite("niams"),
        patterns=[words(r"achilles", r"back of (?:my )?heel"), near(r"heel|calf|calves")],
        actions=LOWER_IMPACT,
    ),
    CheckinRule(
        "hamstring_groin", "Hamstring or groin strain",
        "You mentioned a hamstring or groin strain, so running and hard efforts are eased today.",
        "Strains are aggravated by sprinting, sudden starts and stops, and quick side-to-side moves. Ease back with "
        "rehab-style strength and flexibility before hard running.",
        cite("niams", "cc_injuries"),
        patterns=[words(r"pulled (?:my )?(?:hamstring|groin)", r"(?:hamstring|groin) (?:pull|strain)"), near(r"hamstring|groin|adductor")],
        actions={"Run": Action(to_sport="LOW_IMPACT", easy=True, scale=0.8), "Strength": Action(to_sport="Mobility", scale=0.8),
                 "hard": Action(easy=True)},
    ),
    CheckinRule(
        "lower_body_pain", "Lower-body pain",
        "You mentioned lower-body pain, so running is swapped for low-impact work and hard efforts are eased.",
        "Running puts two to three times your body weight through your legs. Keep to pain-free movement, and see a "
        "provider if it isn't improving.",
        cite("niams", "cc_injuries"),
        patterns=[near(r"ankle|knee|hip|foot|feet|toe|heel|arch|shin|achilles|calf|calves|hamstring|quad|groin|it band|itb|plantar")],
        actions=LOWER_IMPACT,
    ),
    CheckinRule(
        "shoulder", "Shoulder pain",
        "You mentioned shoulder pain, so swimming and upper-body strength are swapped for easier work.",
        "Rotator cuff tendinitis and impingement (swimmer's shoulder) come from repeated overhead motion such as "
        "swimming strokes. Rest the overhead movement; see a provider if lifting your arm stays painful or limited.",
        cite("niams", "cc_injuries"),
        patterns=[words(r"rotator cuff", r"swimmer'?s shoulder", r"impingement"), near(r"shoulder|rotator")],
        actions={"Swim": Action(to_sport="BIKE_OR_CROSS", easy=True), "Strength": Action(to_sport="Mobility", scale=0.8)},
    ),
    CheckinRule(
        "elbow_wrist", "Elbow or wrist pain",
        "You mentioned elbow or wrist pain, so strength work and hard swimming are eased today.",
        "Tennis and golfer's elbow come from repeated forearm and grip use. Ease off gripping and pulling work.",
        cite("niams", "cc_injuries"),
        patterns=[words(r"tennis elbow", r"golfer'?s elbow"), near(r"elbow|wrist|forearm")],
        actions={"Strength": Action(to_sport="Mobility", scale=0.8), "Swim": Action(easy=True)},
    ),
    CheckinRule(
        "back_pain", "Back pain",
        "You mentioned back pain, so strength becomes gentle mobility and hard efforts are eased.",
        "Keep moving gently; get care for numbness, weakness, or pain that travels down a leg.",
        [],
        patterns=[near(r"back|spine|lumbar|sciatic\w*")],
        actions={"Strength": Action(to_sport="Mobility", scale=0.8), "hard": Action(easy=True)},
    ),
    CheckinRule(
        "menstrual_symptoms", "Period symptoms",
        "You mentioned period symptoms, so hard work is optional-easy today.",
        "Exercise is safe during your period and may ease cramps for some people. There isn't enough evidence to "
        "change training by cycle phase, so this only responds to how you feel. If cramps or tiredness regularly "
        "limit your activity, talk to a provider.",
        cite("harvard_cycle", "cc_cycle"),
        patterns=[words(r"period (?:cramps|pain)", r"menstrual\w*", r"on my period", r"pms", r"heavy period",
                        r"my period")],
        actions={"hard": Action(easy=True, scale=0.9)},
    ),
    CheckinRule(
        "run_down", "Low energy or high soreness",
        "Your check-in shows high soreness, low energy or very poor sleep, so hard or long work is easier and shorter today.",
        "Ongoing fatigue that doesn't improve with rest and good nutrition is worth checking with a medical professional.",
        cite("alexandria"),
        min_soreness=4,
        actions={"hard": Action(easy=True, scale=0.8)},
    ),
]

# --- profile conditions (weekly plan) -----------------------------------------------------


@dataclass
class ProfileCondition:
    key: str
    label: str
    pattern: re.Pattern
    note: str
    sources: list[dict]
    # Plan changes: "low_impact" (hard running -> low-impact, runs shorter),
    # "no_hard_back_to_back", "no_ramp" (hold load, don't build), "no_overhead".
    limits: set[str] = field(default_factory=set)
    group: Optional[str] = None  # e.g. "autoimmune", used by check-in rules


PROFILE_CONDITIONS: list[ProfileCondition] = [
    ProfileCondition(
        "inflammatory_arthritis", "Inflammatory arthritis / lupus",
        words(r"rheumatoid", r"\bra\b", r"psoriatic arthritis", r"lupus", r"\bsle\b", r"ankylosing", r"spondyl\w*"),
        "With inflammatory arthritis or lupus, moderate training is safe for most people and combining aerobic and "
        "strength work helps most. Hard sessions aren't scheduled on back-to-back days, and running is kept easy "
        "and shorter. Report flares in your check-in to scale a day down.",
        cite("luo2024", "aii", "welltory"),
        limits={"low_impact", "no_hard_back_to_back"}, group="autoimmune",
    ),
    ProfileCondition(
        "arthritis", "Arthritis / joint health",
        words(r"arthritis", r"osteoarthritis", r"joint pain"),
        "For arthritis, low-impact exercise like swimming is especially helpful, so running stays easy and shorter.",
        cite("livmed", "aii"),
        limits={"low_impact"},
    ),
    ProfileCondition(
        "multiple_sclerosis", "Multiple sclerosis",
        words(r"multiple sclerosis", r"\bms\b"),
        "With MS, heat can bring on symptoms and some reactions are delayed: train in cooler conditions or indoors "
        "when it's hot, include balance work, and watch how you feel the next day.",
        cite("welltory", "aii"),
        limits={"no_hard_back_to_back"}, group="autoimmune",
    ),
    ProfileCondition(
        "lupus_sun", "Lupus sun sensitivity",
        words(r"lupus", r"\bsle\b"),
        "With lupus, use sun protection for outdoor sessions.",
        cite("welltory"),
        group="autoimmune",
    ),
    ProfileCondition(
        "sjogrens", "Sjögren's",
        words(r"sj[oö]gren\w*"),
        "With Sjögren's, regular strength work has been linked with less fatigue and pain, so keep your strength sessions.",
        cite("aii"),
        group="autoimmune",
    ),
    ProfileCondition(
        "autoimmune_general", "Autoimmune condition",
        words(r"autoimmune", r"hashimoto\w*", r"graves", r"celiac", r"coeliac", r"crohn\w*", r"colitis", r"\bibd\b",
              r"psoriasis", r"myositis", r"vasculitis", r"scleroderma", r"type 1 diabetes", r"\bt1d\b"),
        "With an autoimmune condition, plan sessions with an easier version for bad days, avoid stacking hard days, "
        "and use your check-in to report flares; the day's plan will scale down.",
        cite("aii", "welltory", "cc_autoimmune"),
        limits={"no_hard_back_to_back"}, group="autoimmune",
    ),
    ProfileCondition(
        "pem", "Post-exertional malaise / ME/CFS / long COVID",
        words(r"post[- ]exertional", r"\bpem\b", r"me/?cfs", r"chronic fatigue", r"long covid"),
        "With post-exertional malaise, the plan holds your load steady instead of building, and every session can be "
        "shortened. Pace within your energy envelope; increase only when symptoms stay at baseline for 24–48 hours.",
        cite("aii", "welltory"),
        limits={"no_ramp", "no_hard_back_to_back"},
    ),
    ProfileCondition(
        "heart_bp", "Heart condition or high blood pressure",
        words(r"heart (?:disease|condition|failure)", r"hypertension", r"high blood pressure", r"arrhythmi\w*", r"afib"),
        "With heart or blood-pressure conditions, check with your clinician before increasing training, and stop "
        "for chest pain, unusual breathlessness, fainting or a racing heartbeat.",
        cite("welltory", "livmed"),
    ),
    ProfileCondition(
        "shoulder_history", "Shoulder injury history",
        words(r"rotator cuff", r"swimmer'?s shoulder", r"impingement", r"shoulder (?:injury|surgery|tear|dislocation)"),
        "With your shoulder history, swims stay technique-focused and shorter; skip paddles and heavy overhead lifting.",
        cite("niams", "cc_injuries"),
        limits={"no_overhead"},
    ),
]

# Age notes come from a fitness magazine, so they are gentle suggestions only.
AGE_NOTES: list[tuple[int, str]] = [
    (60, "From your 60s, keep strength and mobility work and add balance practice (e.g. single-leg stands)."),
    (40, "From your 40s, regular strength training becomes more important to support muscle and bone."),
]


def match_profile(text: str) -> list[ProfileCondition]:
    seen, out = set(), []
    for c in PROFILE_CONDITIONS:
        if text and c.pattern.search(text) and c.key not in seen:
            seen.add(c.key)
            out.append(c)
    return out


def age_note(age: Optional[int]) -> Optional[tuple[str, list[dict]]]:
    if not age:
        return None
    for threshold, note in AGE_NOTES:
        if age >= threshold:
            return note, cite("aaptiv")
    return None
