# Specification

> EDITING DIRECTIVE: DEVELOPER AND AGENT EDIT THIS FILE COLLABORATIVELY. THE DEVELOPER MUST REVIEW AND APPROVE ITS CONTENT.

Purpose: Keep a concise, testable description of what the project should do now and how the system is structured to do it.

## Working agreement

Developer: Approve the intended behavior and the system's structure, test directly, understand each part well enough to explain it in your own words, and update this file whenever either changes.

Agent: Read the project documents and inspect the project. Turn the Developer's decisions into acceptance checks without inventing product choices or freezing details that still need testing. Propose structures suited to the project's scope, with their trade-offs, in plain language. Keep the architecture consistent with the actual project and point out where they have drifted apart. Do not restructure the project without the Developer's approval.

## Intended experience

An athlete signs up, completes onboarding (basics, training goal, health notes, a device-specific data guide), and lands on a dashboard built from their own data. They can:

- see this week's plan, built for their goal and recent training, and edit, move, skip or restore any session;
- log workouts and check in daily (sleep, HRV, energy, soreness, notes); the day's sessions adjust by rule and say why;
- get daily nutrition targets and a clock-timed race-day fueling plan adjusted for weather, altitude and health;
- review recovery trends (HRV, resting HR, sleep, fitness/fatigue);
- read an AI coach message grounded in their data, with sources;
- switch between customary and metric units; use it on phone or desktop.

## Behavior and acceptance checks

Approved behavior (all verified in the deployed app or by the 148 backend tests unless noted).

| Feature | Works when | Failure / edge cases |
|---|---|---|
| Auth & isolation | Every API route requires a Clerk JWT; athlete identity comes from the token, never the client. | Unauthenticated request → 401. Two accounts never see each other's data. |
| Honest data | Missing data shows an empty state, never sample values (no demo fallback since Dec 3). | No HRV → no readiness score is invented; tiles for metrics no source provides are not shown. |
| Data sources | Intervals.icu (OAuth or API key), Strava, file upload (.fit / zip / Apple Health export), Health Auto Export push. | Partial pushes never blank earlier fields; Strava excluded from AI; disconnect deletes data; provider tokens encrypted. |
| Onboarding | New users are redirected until they finish or skip. | OAuth returns only to allowlisted pages. |
| Weekly plan | Phase from race date; load ≤ +8%/week; every 4th week easier; readiness, injuries and profile conditions shape it; reasons and sources shown. | Low history → entry-level floor; race week ends on race day; no-race goals (gym, general, mobility) get their own weeks. |
| Session edits | Move (swaps if taken), change sport/length, skip; Undo restores the exact original and swap partner. | Totals exclude skipped sessions. |
| Check-in adjustments | 20 rules, most protective first (emergency → rest + seek care; pain → low-impact; illness → rest; low energy → easier). | Never overrides athlete edits; skips sessions already done; re-saving replaces, not stacks; separate undo. |
| Workout logging | Logs estimate load; planned-vs-done chart; rest of week trimmed ≤30% or raised ≤10%. | |
| Race | Goal race with optional URL import; nutrition plan per leg. | Page text goes to AI only if robots.txt/content signals allow. Fetch is SSRF-guarded. |
| AI coach | Cached per local day and inputs; pinned model + fallback; rule-based content if AI fails. | Retries after 30 min if the AI failed; manual refresh available. |
| Units | Display converts; storage stays metric. | |
| Mobile | Bottom tab bar (Home, Plan, Race, Fuel, Profile) below the `lg` breakpoint; no horizontal scroll. | |

Provisional / not built: native iOS app, direct Oura/Garmin/WHOOP APIs, race-time predictions, payments.

## Architecture

### Overview

```
 Browser (Next.js 16, Clerk session)
        │  HTTPS + JWT
        ▼
 FastAPI backend (Cloud Run) ── routers: profile, training, wellness, race,
        │                       coaching, connections, ingest
        ├── services: plan_generator, checkin_adjust, health_rules,
        │             mobility_library, race_nutrition, sync, ai.py
        ├── LangGraph head coach: recovery → training_load → performance →
        │             nutrition → diabetes → weather → race_strategy → Gemini
        ▼
 Neon Postgres  ◀── Intervals.icu / Strava / uploads / Health Auto Export
```

- **Frontend** (`frontend/`): pages under `src/app/(app)/` (Overview, Plan, Nutrition, Recovery, Race, Profile, Settings), onboarding, Clerk sign-in. Talks only to the backend API.
- **Backend** (`backend/app/`): routers validate input and call services; services hold the rules; agents run the coaching pipeline; models + Alembic migrations define the database.
- **Hosting:** two Cloud Run services; secrets in Secret Manager; database on Neon.

### Data and state

| State | Source of truth |
|---|---|
| Accounts / identity | Clerk (user id mapped to `User`) |
| Profile, goal, race, health notes, units | `athlete` / `race` tables |
| Workouts and recovery measurements | `activity` / `recovery` tables, per source, de-duplicated per user |
| Planned week, edits, check-in changes | `TrainingPlan` / `Workout` (`target_zones` keeps original, changed_by, reason) |
| Workout logs, check-ins | `workout_log`, check-in tables |
| Coach message + cache key | `Recommendation` (`supporting_metrics._cache`) |
| Provider tokens | `data_connections` (Fernet-encrypted) |
| Unit display preference | profile; the frontend renders `{temp:}`, `{pace_run:}`-style tokens |

### Interaction loop

1. The athlete acts (syncs data, logs a workout, saves a check-in, edits a session).
2. The frontend calls the API with the Clerk JWT.
3. The backend updates the database, then re-runs the relevant rules (plan generator, check-in adjustments, load adaptation).
4. The response carries what changed and why (reasons, sources); the page re-renders, e.g. an "Adjusted" badge with an Undo button.
5. The coach message regenerates only when its inputs change (cached per day).

### Visual and content rules

- Tokens in `globals.css`: `--bg #0a0a0b`, `--surface #151517`, `--stroke #2a2b30`, `--muted #8b8b92`, `--lime #d4f54c` (single accent), `--ink #0d0e09`; status colors are reserved for good/warn/bad.
- Type: Geist / Geist Mono. Wordmark "IRONMIND" + "AI COACH".
- Icons: Figma exports in `public/figma`, drawn as CSS masks so active and inactive states share one shape.
- Layout: desktop sidebar + top bar; mobile header + bottom tab bar; cards from `components/ui/*`.
- Content: plain, direct language; every health rule shows its sources; no fabricated metrics; medical notes say to see a provider when needed.

### Structure rules

- Routers stay thin; logic lives in `services/`. One service per domain (plan, check-in, health rules, mobility, nutrition).
- Health knowledge is data with sources attached: `health_rules.py` (rules that change the plan), `mobility_library.py` (routines) and `health_references.py` (reference text that grounds the AI message, never changes the plan). New rules go there, not as special cases in routers.
- All AI calls go through `services/ai.py`; every AI feature has a rule-based fallback.
- Schema changes only through Alembic migrations.
- Frontend API calls live in `src/lib/*Api.ts`; shared UI in `components/ui`.
- No secrets in the repo; transcripts are redacted on export.

### Decisions and changes

- **Kept the modular monolith** (Next.js + FastAPI) rather than microservices: the problems were correctness, not scale.
- **Removed Celery/Redis**: they crashed and were unneeded once the blocking Gemini call was fixed and coaching was cached.
- **Rule-based plan and health adjustments, AI only for the message**: predictable, testable, sourced, and still works without the AI.
- **Intervals.icu + Health Auto Export instead of direct device APIs**: provider approval and terms.
- **Figma redesign (Phase 4)**: replaced the red theme with lime-on-black tokens across all pages; mobile dock reduced to a tab bar after testing showed it took too much screen.
- **Coaching cache (Phase 4)**: the AI was re-running on every page view and exhausting quota.
