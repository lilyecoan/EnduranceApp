# Plan

> EDITING DIRECTIVE: DEVELOPER AND AGENT EDIT THIS FILE COLLABORATIVELY. THE DEVELOPER MUST REVIEW AND APPROVE ITS CONTENT.

Purpose: Track the five-week map, the next build checkpoints, testing, and simplification reviews.

## Working agreement

Developer: Choose priorities, plan only the next few checkpoints in detail, test results directly, and keep the map current.

Agent: Read the project documents and inspect the project. Where practical, keep each checkpoint small enough to run and judge. Do not expand scope or mark the Developer's verification complete.

## Five-week map

| Phase | Planned | Delivered (commits) |
|---|---|---|
| 1 (Oct 26–Nov 2) | Trustworthy baseline | Clerk auth, Alembic, per-user persistence, numeric bug fixes, honest UI, 15 tests (`f748bae`, `f698219`, `90f15e0`) |
| 2 (Nov 2–9) | Real data + deploy | Intervals.icu/Strava/upload sources, encrypted tokens, Cloud Run + Neon, onboarding, health-aware coaching, units toggle (`bd0617f`, `d242937`) |
| 3 (Nov 9–16) | Logging, race, more data | Workout logs + load chart, race goals + URL import, race-day nutrition, Health Auto Export, daily check-ins (`dd5dfe3`) |
| 4 (Nov 16–30) | Design + real plans | Figma UI redesign, weekly plan generator, real nutrition/recovery, coaching cache (`47fbf3d`, `fa1ab06`) |
| 5 (Nov 30–Dec 7) | Finish + showcase | Session editing, check-in adjustments, research-based health rules, paid Gemini tier, Mobility goal, Oura guidance (`6a319cc`, `a4acaec`, `85eeaa4`); breakdown and debrief |

## Checkpoints

Remaining for Phase 5:

1. **Final verification pass** of the live site signed in: onboarding → plan → edit/undo → check-in adjustment → nutrition → race → mobility goal, on desktop and phone width. Check against `spec.md` acceptance checks.
2. **Simplification review** (below) and any approved cleanups; re-run tests and build.
3. **Breakdown** written, exported to `breakdown/breakdown.pdf`, every page checked.
4. **Debrief** added and completed.
5. **Final snapshot**: transcripts, `commit-log.txt`, push, ZIP.

## Testing and evidence

- Backend: 148 pytest tests pass (plan generator, check-in rules, mobility library, Health Auto Export ingest, race training, auth). Run: `cd backend && .venv/bin/pytest`.
- Frontend: `npm run build` succeeds (type check + build) before each deploy.
- Deploy checks (Dec 2): `/health` → `{"status":"ok","database":true}`; protected routes return 401 without auth; `/sign-in` returns 200.
- Bugs found while testing and fixed: retired Gemini model (404) broke all coach messages; a stuck transaction held DB locks for days; check-in skipped moved sessions and undo reverted the move; "crashed my bike" matched the post-exertional-crash rule; gym strength sessions dropped at low volume; Figma swim/run icons white on white.
- Peer testing (feedback paraphrased, non-identifying) and the revisions made:

| What testers asked for | Revision | Shipped |
|---|---|---|
| A place on the Plan page to log how workouts went, and a visual of how they performed | Workout log per session (time, distance, effort, HR, notes) and a planned-vs-done load chart that adapts the week | `dd5dfe3` |
| A race-day nutrition breakdown for their chosen event, on top of everyday nutrition | Clock-timed race-day fueling plan per leg, adjusted for weather, altitude and health | `dd5dfe3` |
| A place to paste the event's URL and pull data such as weather and distances | Race URL import (schema.org data, robots.txt-aware) plus forecast/typical weather | `dd5dfe3` |
| Apple Health and Garmin data without official API access, and other ways to add data | Health Auto Export push, Intervals.icu for Garmin, file upload, daily check-in; device-specific onboarding guides | `bd0617f`, `d242937`, `dd5dfe3` |
| A mobility option for a tester recovering from a spine injury who isn't racing | Mobility goal with personalized routines (spine-safe and injury-aware drills) | `85eeaa4` |

Verified by the backend tests for each feature and by checking the deployed pages after each release.

## Simplification reviews

- **Phase 3–4 (done in the build):** removed mock data files and the shared Garmin login fallback; removed Celery/Redis; removed invalid race-time estimators; moved every AI call into one `ai.py` helper; reduced the mobile dock to the tab bar.
- **Phase 5 (Dec 3):** the Agent reviewed the backend services, agents and routers, the frontend pages and the Phase 5 screenshots. Findings:

| # | Finding | Evidence | Proposed change | Decision |
|---|---|---|---|---|
| 1 | **Bug carried over from the original review:** the "Primary limiter" picks the *strongest* known sport, not the weakest | `performance_agent.py:64` uses `min()` over an order that starts at "elite"; an elite swimmer with a beginner bike would see "Swim (elite)" as their limiter | Pick the weakest known level, and hide the card when fewer than two sports are known | **Fixed.** Limiter is now the weakest known sport; unknown with fewer than two known sports or all equal. Two new tests. Profile explains what to add. |
| 2 | Spec and code disagree on demo data | `spec.md` says missing data never shows sample values, but `useGarminData` still falls back to `mockData.ts` with a "Demo data" banner, and Settings/onboarding copy promises "clearly labeled demo data" | Replace demo fallback with empty states and update the copy, or update the spec to allow clearly labeled demo data | **Fixed (code changed, spec kept).** No demo fallback: the backend returns empty values (`source: none`), pages show missing data and a prompt to check in or connect; Settings/onboarding copy updated. Also stops the AI coach being fed sample numbers for new users. |
| 3 | Dead code | `garmin_service.py` (231 lines): the shared-login `GarminService` class is no longer called; only `demo_snapshot()` is used | Delete the class; keep the snapshot shape (or remove it with #2) | **Fixed.** Deleted `garmin_service.py`, `mockData.ts`, `DemoBanner.tsx`, the `garminconnect` dependency and the unused `GARMIN_EMAIL/PASSWORD` settings. |
| 4 | Duplicated rule | `NO_RACE_GOALS` defined in both `routers/race.py` and `services/plan_generator.py` (plus the frontend `GOALS` list) | Router imports it from the plan generator so a new goal is added in one place | **Fixed.** The race router imports `NO_RACE_GOALS` from the plan generator. |
| 5 | Button for a source that can't connect | Settings shows "Connect Strava" while Strava OAuth isn't configured on the server; the screenshot also shows the hint rendered as "Stravaisn't" | Hide or disable Connect when OAuth is unavailable; fix the hint spacing | **Fixed.** Connect button only appears when sign-in is configured; the hint points to the API key option. |
| 6 | Crowded screens (Developer's own note) | Overview opens with the full check-in form above the coach message; the sidebar "Ask your AI coach" card repeats the coaching link | Collapse the check-in to one line once saved; drop the duplicate card | **Fixed.** A saved check-in collapses to one row; removed the sidebar "Ask your AI coach" card (it implied a chat that doesn't exist); removed Body Battery, Stress and Recovery Time tiles, which no current source provides. |
| 7 | Two health knowledge modules | `health_references.py` (sources that ground the AI message) and `health_rules.py` (rules that change the plan) | Keep both; they do different jobs. Document the split in `spec.md` | **Kept.** Different jobs; split documented in `spec.md`. |


Result: 148 backend tests pass (146 + 2 limiter tests); frontend build and type check pass. Net code removed: the shared Garmin login service, the mock snapshot and the demo banner.
