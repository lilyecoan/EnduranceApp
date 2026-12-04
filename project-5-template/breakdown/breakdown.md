# Project Breakdown

> EDITING DIRECTIVE: THE DEVELOPER WRITES THIS FILE AND MAY ASK THE AGENT FOR HELP. THE DEVELOPER MUST REVIEW AND APPROVE ITS CONTENT.

> DRAFT (Dec 3, 2026): drafted by the Agent from the code, commits, documents and Lily's notes. Lily reviews and edits before exporting the PDF.

---

**IRONMIND** · AI COACH

# IronMind AI

Lily Coan
AET 330T AI Explorations, Fall 2026
December 7, 2026

Try it: https://ironmind-frontend-791083803602.us-central1.run.app
Repository: https://github.com/lilyecoan/EnduranceApp

![IronMind logo and athlete card](Screenshots/Branding.png)

![IronMind Race Strategy page](Screenshots/Race%20Strategy.png)
*Race Strategy: the athlete's own race with distances, a countdown and race-day conditions averaged from past years.*

## Overview

IronMind AI is a web app that coaches endurance athletes from their own data. It reads workouts and recovery from their watch or phone, builds a weekly training plan that adapts to what they actually did and how they feel, and plans daily and race-day nutrition. It also explains every recommendation with reasons and sources. It is for amateur triathletes, runners and gym/mobility athletes, especially people managing chronic illness or injuries.

There are millions of sports apps and plans to follow, but almost none take health conditions, injuries or truly personal data into account. As someone with multiple autoimmune conditions who trains with people who also live with chronic illness or injuries, I want people to feel they can take back control of their bodies and train on their own terms. IronMind gives them a plan built for them, not a generalized one, in one place that holds everything they need, and the confidence to reach their goals despite the hardships they face.

## Goals

**Experience goals:** see a plan built from your own numbers within minutes of signing up; feel the week react to your workouts, check-ins and health notes; never see fabricated numbers; use it comfortably on phone and desktop.

**Technical goals:** secure multi-user accounts with isolated data; real data intake without a native app; a coaching pipeline grounded in the athlete's data with rule-based fallbacks; a deployed public service.

**How they changed:** the plan and health adjustments became rule-based rather than AI-generated, so they are predictable and sourced. The native iPhone app was replaced by Health Auto Export. Gym and Mobility goals were added alongside races. A full UI redesign was added in Phase 4.

## Starting point and tech stack

I extended my own earlier prototype, EnduranceApp (Sep 9, 2026). A repository review showed it was not trustworthy: it had no authentication, and a single shared Garmin login served one person's data to every user. Missing data was filled with sample values, and the math was wrong (one formula estimated an 835-hour race). Phase 1 rebuilt that baseline before any new features.

| Layer | Choice | Why |
|---|---|---|
| Frontend | Next.js 16, React 19, Tailwind, Recharts | Existing code; good mobile layout and charts |
| Auth | Clerk | Secure sign-in without building auth myself |
| Backend | FastAPI, async SQLAlchemy, Alembic | Existing code; typed APIs; managed migrations |
| Coaching | LangGraph agents + Google Gemini (paid tier, pinned model with fallback) | Structured pipeline; the AI writes the coach message from computed facts |
| Database | Neon Postgres | Managed, free tier, works with Cloud Run |
| Hosting | Google Cloud Run + Secret Manager | Public URL, secrets out of the repo |
| Data | Intervals.icu, Strava, file upload, Health Auto Export | Real device data without provider business approval |
| AI tools | Claude Code, Figma (via the Figma MCP), ChatGPT | I built with Claude Code by giving it a brief, specs, a plan and research, then the design through the Figma MCP. It took many iterations and prompts, plus rule-based files for medical data and research. ChatGPT generated the hero image for each goal |

## Design

The design comes from my IronMind Figma file: near-black surfaces, one lime accent (`#d4f54c`), sport colors for swim, bike and run, and Geist type, with an "IRONMIND / AI COACH" wordmark. I kept it consistent with shared color tokens in `globals.css` and reusable card and button components. Icons are exported from Figma and drawn as CSS masks, so active and inactive states use one shape. Desktop has a sidebar and top bar; on mobile there is a header and a bottom tab bar (Home, Plan, Race, Fuel, Profile). I first built the full Figma dock, then cut it to the tab bar because it took up too much of the phone screen.

![Figma design file](Screenshots/Figma.png)
*The IronMind Figma file: Race Strategy desktop and mobile frames and the shared component set, which Claude Code implemented through the Figma MCP.*

![Overview dashboard](Screenshots/Overview.png)
*Overview: the daily check-in, then the Head Coach message written from the athlete's recovery data and health notes.*

![Mobile view](Screenshots/Mobile.jpeg)
*Mobile: the Race Strategy page on an iPhone, with the bottom tab bar (Home, Plan, Race, Fuel, Profile).*

## How the system works

```
 Browser (Next.js, Clerk)  ──HTTPS + login token──▶  FastAPI backend (Cloud Run)
                                                      │  routers → services (rules)
                                                      │  LangGraph coach → Gemini
                                                      ▼
 Intervals.icu / Strava / uploads / Health Auto Export ──▶  Neon Postgres
```

In plain terms:

1. **Data in.** Workouts and recovery (HRV, resting HR, sleep, weight) arrive from the athlete's chosen source and are stored per athlete. The daily check-in can override that day's device values.
2. **Weekly plan.** A rule-based generator decides the training phase from the race date (base, build, peak, taper). It raises load at most 8% a week from recent training, with every fourth week easier. It trims the week when recovery signals are poor and respects injuries and health conditions. Each week lists its reasons.
3. **Adjustments.** When the athlete logs a workout, the rest of the week rebalances. When they save a check-in, 20 rules (most protective first) can change today's sessions. Pain moves running to swimming, illness means rest and chest pain means seek care. Every change shows its sources and can be undone. The athlete's own edits are never overridden.
4. **Coach.** The LangGraph pipeline computes recovery, load, nutrition, weather and race facts. Gemini then writes the coach message. The result is cached per day, so the AI isn't re-run on every page view. If the AI fails, rule-based content is shown instead.
5. **Screens.** The frontend renders it all, converting units for display while storage stays metric.

**Keeping it lean:** routers stay thin and logic lives in one service per domain. Health and mobility knowledge is stored as data with sources attached. Every AI call goes through one helper. I removed mock data, Celery/Redis and invalid estimators instead of patching around them. A final simplification review found a leftover bug (the "primary limiter" picked the strongest sport, not the weakest), a demo-data fallback that contradicted the spec, dead Garmin login code and crowded screens; I fixed all of them.

## Process and key decisions

It began as a training plan just for me, for Ironman 70.3 around my own health conditions. I saw that the same approach could scale to many events and to people with multiple chronic illnesses or injuries. From pitch to finish: Phase 1 baseline → Phase 2 real data and deploy → Phase 3 logging, race and check-ins → Phase 4 redesign and real plans → Phase 5 editing, health rules and mobility.

1. **Rules vs. AI for health adjustments.** I could have had the AI decide how to change workouts. I chose rules researched from 11 sources (Cleveland Clinic, NIAMS, a 2024 systematic review, Harvard and others) because medical changes need to be predictable, testable and cited. Where sources gave no answer (e.g. glucose thresholds, cycle-phase training), the app has no rule rather than an invented one.
2. **How to get device data.** Official Garmin access needs business approval, and the old shared-login approach was unsafe. I used Intervals.icu and file upload for Garmin, and Health Auto Export for Apple Health. For Oura, its API terms restrict AI use, so I chose Oura → Apple Health instead of a direct API.
3. **Respecting data terms.** Strava data is shown but never sent to the AI (Strava's terms). The race page importer checks robots.txt and AI content signals, so ironman.com pages aren't read by the AI.
4. **AI cost and reliability.** The coach re-ran on every page view and hit free-tier quota. I added caching, then moved to a paid key, so athlete data isn't used for training. I also pinned the model with a fallback after a retired model broke every message.
5. **Redirecting the Agent.** I noticed the plan, nutrition and recovery pages were still showing mock data and asked why; that led to the real plan generator and real data pages. I also had the Agent cut the mobile dock to a tab bar, and later had it narrow a check-in rule after "crashed my bike" was misread as an exhaustion crash. I also caught that the coach was burning through the free AI quota by re-running on every page view, and directed the caching and the move to a paid key.

**Scope changes:** added the Figma redesign, check-ins, health rules and the Mobility goal. Cut payments, the native iOS app, direct wearable APIs and race-time predictions (no validated model).

## Testing and results

- 148 automated backend tests cover the plan generator, check-in rules, mobility routines, data ingest and auth. The frontend build is type-checked before each deploy, and the live health check and auth checks are run after each deploy.
- Bugs caught in testing: a stuck database transaction holding locks for days; check-in changes that undid a moved session; gym strength sessions dropped at low volume; invisible icons.
- **Peer testing** shaped most of Phases 3–5. Testers asked for:
  1. a place on the Plan page to log how workouts went, and a visual of how they performed → workout logs and a planned-vs-done load chart that adapts the week;
  2. a race-day nutrition breakdown for their own event, on top of everyday nutrition → a clock-timed fueling plan per leg, adjusted for weather, altitude and health;
  3. a way to paste the race's URL and pull its weather and distances → race URL import plus forecast weather;
  4. Apple Health and Garmin data without official API keys, and other ways to add data → Health Auto Export, Intervals.icu, file upload and the daily check-in, with device-specific onboarding guides;
  5. a mobility option from a tester recovering from a spine injury who isn't racing → the Mobility goal, with spine-safe, injury-aware routines for people who need a recovery plan rather than a race plan.
![Training Plan](Screenshots/Training%20Plan.png)
*Peer feedback #1: logged workouts appear on each session with effort and notes, the load chart compares planned and done, and a check-in about lower-body pain has adjusted a session (with Undo).*

![Race-day timeline](Screenshots/Race%20Strategy%20Timeline.png)
*Peer feedback #2: the race-day timeline, with every carb, fluid, sodium and caffeine target timed to the minute.*

![Daily nutrition](Screenshots/Nutrition.png)
*Peer feedback #2: everyday nutrition, scaled to today's planned session and the athlete's dietary notes (gluten-free ideas).*

*Peer feedback #3: the race URL and its imported distances and location appear on the Race Strategy page above ("Race page" and "Edit race").*

![Settings and data sources](Screenshots/Settings.png)
*Peer feedback #4: data sources, with Intervals.icu connected (12 workouts and 26 wellness days synced) plus Strava, Apple Health (Health Auto Export) and upload options.*

![Recovery analytics](Screenshots/Recovery.png)
*Recovery from real synced data: HRV, sleep and resting heart rate over 30 days, with honest "no data" tiles.*

![Athlete Profile](Screenshots/Athlete%20Profile.png)
*Peer feedback #5: the goal picker, which now includes Mobility next to every race type, gym and general fitness, above the athlete's metrics and medical notes.*

**Goals vs. result:**

- **Met:** the app is built and functional, and I and my testers can use it ourselves. I like the direction of both the UX and the UI, and the plans it gives: it correctly modifies them based on each user's needs, and it is easy to use. It is live at a public URL with secure, separate accounts, and missing data shows as missing instead of invented numbers.
- **Stretch goals:** plan editing, check-in adjustments, race URL import, and the gym and mobility goals are done. Direct wearable APIs are deferred (Garmin goes through Intervals.icu; Oura through Apple Health). The native iOS app was cut in favor of Health Auto Export.
- **Still to improve:** some screens feel crowded and need a cleaner layout, and I still need a better way to bring in third-party data like Garmin and Apple Health. Race-time predictions (removed until a validated model exists) and payments are not built.

## Reflection

**What I learned.** An AI agent can build a lot very fast, but only if I direct it and check it. Several times the app looked finished while still running on mock data, or a rule misread a sentence. I only caught that by using the app myself. I also learned that the hardest parts of a health app aren't the code: they're the API terms (Strava, Oura, race websites), privacy, and deciding what the app should *not* say when the research doesn't give an answer.

**What I'd do differently.** I would test with real users earlier: most of my best features came straight from peer feedback. I would also apply for device API access early and plan the data intake around those limits from day one, instead of discovering them mid-build.

**Where it could go next.** Direct Oura and Garmin connections once their terms allow it, a native iPhone companion, a preferences or chat area so athletes can say which days and workouts they prefer, and testing with more athletes living with chronic illness and injuries so the rules keep improving.

## Credits and sources

- **Code libraries:** Next.js, React, Tailwind CSS, Recharts, lucide-react (MIT/ISC); FastAPI, SQLAlchemy, Alembic, Pydantic, LangGraph/LangChain, httpx, fitdecode, beautifulsoup4 (MIT/BSD); Geist font (SIL OFL).
- **Services:** Clerk, Google Gemini API, Neon, Google Cloud Run, Intervals.icu, Strava API, Health Auto Export, Open-Meteo (CC BY 4.0), MedlinePlus (NLM).
- **Health and mobility sources:** Cleveland Clinic, NIAMS (NIH), Luo et al. 2024 (J Sport Health Sci), Autoimmune Institute, Welltory, Harvard Chan / Apple Women's Health Study, Aaptiv, Alexandria Emergency Hospital, LIV MED, Nike, Built With Science, BarBend, AAOS OrthoInfo, NHS, Bone Health & Osteoporosis Foundation, ACSM (Garber et al. 2011); full links in `docs/health-rules-research.md`.
- **Nutrition:** ACSM and ISSN position stands.
- **Design:** my own IronMind Figma file. Hero images for each goal (triathlon, running, gym, mobility, general fitness) AI-generated with ChatGPT (OpenAI).
- **AI assistance:** built with Claude Code (Anthropic); transcripts in `transcripts/`.

---

## Exporting the PDF

When the breakdown is complete, work with the Agent to export it as `breakdown.pdf` in this folder. Check every page of the PDF before submitting.
