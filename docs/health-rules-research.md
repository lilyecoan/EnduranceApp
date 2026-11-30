# Health rules: research and sources

IronMind adjusts training from what athletes report (daily check-in) and what their profile lists (conditions, injuries, age). The adjustments are **rule-based**, not AI-generated, so they are predictable, work without the AI, and stay conservative on medical topics. This document records where each rule comes from.

- Code: `backend/app/services/health_rules.py` (knowledge base), `checkin_adjust.py` (check-in rules), `plan_generator.py` (weekly plan).
- Every rule shown to the athlete links its sources in the app.
- Sources were read on Nov 30, 2026. Wording in the app is paraphrased; no source text is reproduced.

## Sources

| Key | Source | Type | Used for |
|---|---|---|---|
| `cc_injuries` | [Cleveland Clinic: Sports Injuries](https://my.clevelandclinic.org/health/diseases/22093-sports-injuries) | Medical institution | Injury red flags, RICE as first aid, swimmer's shoulder, runner's knee, return only after rehab |
| `niams` | [NIAMS (NIH): Sports Injuries](https://www.niams.nih.gov/health-topics/sports-injuries) | Government (NIH) | Acute vs. overuse injuries, red flags, which activities aggravate each injury (running forces 2–3× body weight, overhead swimming, cycling and runner's knee) |
| `cc_autoimmune` | [Cleveland Clinic: Autoimmune Diseases](https://my.clevelandclinic.org/health/diseases/21624-autoimmune-diseases) | Medical institution | Disease list, flares, emergency signs |
| `luo2024` | [Luo et al. 2024, J Sport Health Sci (PMC11117003)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11117003/) | Systematic review (87 studies) | Moderate exercise is safe for most people with autoimmune disease; combined aerobic + strength training is most consistent |
| `aii` | [Autoimmune Institute: low-impact approaches](https://www.autoimmuneinstitute.org/articles/exercise-and-autoimmune-disease-evidence-based-low-impact-approaches-3/) | Secondary (expert interviews) | Low-impact options, avoiding back-to-back training days, scalable sessions, pacing for post-exertional malaise |
| `welltory` | [Welltory: exercise and autoimmune disease](https://welltory.com/blog/exercise-and-autoimmune-disease) | Secondary (app blog citing guidelines) | Flare rule ("scale down, don't push through"), stop-and-seek-care signs, start low and progress only when back to baseline in 24–48 h, MS heat sensitivity, lupus sun protection |
| `harvard_cycle` | [Harvard Chan / Apple Women's Health Study](https://hsph.harvard.edu/research/apple-womens-health-study/study-updates/exploring-exercise-habits-by-menstrual-cycle-phase/) | Research (observational, 110k participants) | Exercise is safe during a period; not enough evidence to change training by cycle phase |
| `cc_cycle` | [Cleveland Clinic: Cycle syncing](https://health.clevelandclinic.org/cycle-syncing) | Medical institution | Cycle syncing hasn't been studied in a clinical setting; phase suggestions are expert opinion |
| `aaptiv` | [Aaptiv: Fitness for your age](https://aaptiv.com/magazine/fitness-for-your-age-exercises-examples/) | Fitness app magazine | Gentle age notes only (strength from 40s, balance from 60s), labelled "general fitness guidance" |
| `alexandria` | [Alexandria Emergency Hospital blog](https://www.alexandriaer.com/blogs/common-exercise-related-illness-and-injuries-to-know-as-you-start-your-new-year-fitness-journey/) | Hospital marketing blog | Dehydration signs, persistent fatigue worth checking |
| `livmed` | [LIV MED clinic blog](https://livmeddfw.com/blog/common-adult-health-concerns/) | Clinic marketing blog | Fever threshold for seeing a doctor, low-impact exercise for arthritis |

**Could not be read:** [Mayo Clinic: exercise and chronic disease](https://www.mayoclinic.org/healthy-lifestyle/fitness/in-depth/exercise-and-chronic-disease/art-20046049) (blocked automated access, HTTP 403) and [IU Health: common sports injuries](https://iuhealth.org/thrive/nr-common-sports-injuries-and-how-to-treat-them) (timed out). Nothing in the rules comes from them.

## Check-in rules (most protective first)

| Rule | Triggered by (examples) | Today's sessions | Sources |
|---|---|---|---|
| Emergency | chest pain/pressure, fainting, sudden breathlessness, racing heart, stroke signs, severe headache with stiff neck | Rest + call emergency services | cc_autoimmune, welltory, livmed |
| Possible serious injury | can't bear weight, out of place, dislocated, fracture, extreme swelling, heard a pop | Rest + see a provider promptly | niams, cc_injuries, alexandria |
| Head injury | concussion, hit my head | Rest + get cleared (no protocol invented) | cc_injuries |
| Illness | sick, fever, flu, vomiting | Rest | livmed |
| Hot swollen joint | hot and swollen joint | Rest + medical advice | welltory |
| Post-exertional crash | crashed after, PEM, exhausted for days | Gentle mobility only | aii, welltory |
| Dehydration | dizzy, light-headed, dark urine | Easy and shorter | alexandria |
| Unstable glucose (T1D only) | low overnight, hypo | Easy and shorter | general safety (no source covers this) |
| Flare | flare, flaring | Low-impact, easy, shorter | welltory, aii, cc_autoimmune |
| Severe pain | sharp pain, limping, swollen, soreness 5/5 | Gentle mobility only | welltory, cc_injuries |
| Shin / stress fracture | shin splints, shin pain | Run → swim/low-impact | niams, cc_injuries |
| Front-of-knee pain | runner's knee, kneecap pain | Run and bike → swim | niams, cc_injuries |
| Achilles / heel | Achilles, back of heel | Run → low-impact | niams |
| Hamstring / groin | pulled hamstring, groin strain | Run → low-impact, hard → easy | niams, cc_injuries |
| Lower-body pain | ankle/knee/hip/foot pain | Run → low-impact, hard → easy | niams, cc_injuries |
| Shoulder | rotator cuff, swimmer's shoulder | Swim → bike, strength → mobility | niams, cc_injuries |
| Elbow / wrist | tennis elbow, wrist pain | Strength → mobility, swim easy | niams, cc_injuries |
| Back pain | back/lumbar pain | Strength → mobility, hard → easy | general safety |
| Period symptoms | period cramps, PMS | Hard → easy (optional); no phase-based changes | harvard_cycle, cc_cycle |
| Low energy / soreness | soreness ≥4, energy ≤2, very poor sleep | Hard/long → easier and shorter | alexandria |

## Profile conditions (weekly plan)

| Condition | Plan change | Sources |
|---|---|---|
| Inflammatory arthritis / lupus | No hard sessions on back-to-back days; hard running moves to low-impact; runs a bit shorter | luo2024, aii, welltory |
| Arthritis | Runs stay easier and shorter | livmed, aii |
| MS | Heat and delayed-reaction note; no back-to-back hard days | welltory, aii |
| Lupus | Sun-protection note | welltory |
| Sjögren's | Keep strength work | aii |
| Other autoimmune | No back-to-back hard days; flare reporting note | aii, welltory, cc_autoimmune |
| Post-exertional malaise / ME/CFS / long COVID | Load held instead of building | aii, welltory |
| Heart / blood pressure | Clearance and stop-sign note | welltory, livmed |
| Shoulder history | Shorter technique swims, no paddles | niams, cc_injuries |
| Age 40+ / 60+ | Strength / balance notes (labelled general fitness guidance) | aaptiv |

## Deliberate gaps

The sources don't give these, so the app has no rules for them rather than invented ones: concussion return-to-play steps, numeric return-to-run timelines, glucose thresholds for T1D, thyroid heart-rate limits, MS cooling temperatures, IBD fueling, and training changes by menstrual-cycle phase (evidence is insufficient per Harvard and Cleveland Clinic).
