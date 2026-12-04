# Research

> EDITING DIRECTIVE: DEVELOPER AND AGENT EDIT THIS FILE COLLABORATIVELY. THE DEVELOPER MUST REVIEW AND APPROVE ITS CONTENT.

Purpose: Keep the evidence, decisions, and current scope that guide the build.

## Working agreement

Developer: Direct the inquiry toward what the next decision needs, judge sources and options, make the consequential decisions, and keep this file current.

Agent: Read the project documents and inspect the project. Help investigate, compare options, and test assumptions quickly. Verify sources directly.

## Inquiry and decisions

| Question | Evidence | Decision |
|---|---|---|
| Is the prototype trustworthy enough to build on? | Repository review (`EnduranceApp_Implementation_Prompt.md`): no auth, a shared Garmin login serving one person's data to everyone, fabricated fallback data, reversed pace classification, a bike formula estimating ~835 h finishes. Reproduced with synthetic checks. | Fix the baseline first (Phase 1): Clerk auth, per-user data, remove invalid estimators, honest "no data" states. |
| How do we get Garmin data? | Official Garmin Connect Developer Program needs business approval; `garminconnect` uses one account's password and can't isolate users. | Intervals.icu OAuth/API key (syncs Garmin), plus file upload (.fit, Garmin export zip). Data flows since Nov 9. |
| Can Strava data go to the AI? | Strava API terms restrict using data in AI models. | Strava workouts shown in the app but excluded from AI input. |
| How do we read Apple Health without a native app? | HealthKit is on-device only; `HealthKit_Nodejs_Integration_Approaches.pdf` compares options. | Health Auto Export (iPhone app) pushes to a per-athlete REST endpoint (token stored only as a hash); Apple Health export upload as backup. |
| Oura ring? | Oura API terms: restrictions on feeding data to AI, no charging users, 72 h deletion, 10-user dev limit. | Option A: Oura → Apple Health → Health Auto Export. No direct API for now. |
| May the app read race web pages? | robots.txt and Content-Signal headers; ironman.com opts out of AI reading. | Import reads schema.org data; page text goes to the AI only when allowed; athletes can paste guide text. SSRF-guarded fetch. |
| Which AI model/tier? | Gemini 1.5 Pro was retired (404); free tier hit quota and may use content for training. | Paid Tier 1 key in a billed project; pinned `gemini-3.5-flash-lite` with retry and `gemini-3.1-flash-lite` fallback; per-day caching of coaching. |
| Should health adjustments be AI or rules? | Medical topics need predictability and sources; AI output varies. | Rule-based knowledge base (20 check-in rules, profile conditions) from 11 researched sources; AI only writes the coach message. See `docs/health-rules-research.md`. |
| How fast can load increase? | Common coaching guidance on gradual progression and recovery weeks (assumption, not a cited study). | Max 8%/week ramp from recent load or CTL; every 4th week easier. |
| What should mobility routines contain? | Developer-provided sources (Nike, Built With Science, BarBend) plus AAOS, NHS, BHOF, ACSM. | Tagged drill library personalized by sport, injuries, osteoporosis, arthritis and age. |

Evidence vs. assumptions: rows citing terms, reviews or sources are evidence; the 8% ramp and 4-week cycle are standard coaching heuristics I chose, not tested in this project.

## Scope

### Stretch goals

1. ✅ Plan editing and check-in adjustments (Phase 5).
2. ✅ Race URL import (Phase 3).
3. ✅ Gym and Mobility goals.
4. ⏸ Direct wearable APIs (Oura deferred by terms; Garmin via Intervals.icu instead).
5. ✂ Native iPhone companion: cut, replaced by Health Auto Export.

### Scope changes

- Added: Figma UI redesign (Phase 4), daily check-ins, research-based health rules, mobility goal.
- Cut: subscriptions/payments, native iOS app, direct Garmin/WHOOP/Oura APIs, Celery/Redis workers (unneeded once the blocking Gemini call was fixed).
- Changed: race-time predictions removed until a validated model exists.

## Sources and credits

| Item | Link | License / terms | Use |
|---|---|---|---|
| Next.js, React | nextjs.org, react.dev | MIT | Frontend |
| Tailwind CSS | tailwindcss.com | MIT | Styling |
| Recharts | recharts.org | MIT | Charts |
| lucide-react | lucide.dev | ISC | Icons |
| Geist font | vercel.com/font | SIL OFL 1.1 | Type |
| Clerk | clerk.com | Commercial service (free tier) | Auth |
| FastAPI, SQLAlchemy, Alembic, Pydantic | — | MIT | Backend |
| LangGraph / LangChain | langchain.com | MIT | Agent pipeline |
| Google Gemini API | ai.google.dev | Gemini API terms (paid tier) | Coach message, race-page reading |
| Neon Postgres | neon.tech | Commercial service | Database |
| Google Cloud Run / Secret Manager | cloud.google.com | Commercial service | Hosting |
| Intervals.icu API | intervals.icu | API terms | Workouts, wellness |
| Strava API | strava.com | API agreement (no AI use) | Workouts |
| Health Auto Export | healthyapps.dev | App by third party | Apple Health push |
| Open-Meteo | open-meteo.com | CC BY 4.0 | Race weather |
| MedlinePlus | medlineplus.gov | Public domain (NLM) | Health references |
| fitdecode, beautifulsoup4, defusedxml, httpx | PyPI | MIT / BSD | Parsing, fetch |
| Figma design file (IronMind) | Developer's own design | — | UI, icons, hero image |
| Health and mobility sources | see `docs/health-rules-research.md` | Read and paraphrased; no text reproduced | Rules and routines |
| Nutrition guidance | ACSM, ISSN position stands | Cited | Race-day fueling |

| Hero images | `frontend/public/figma/race-hero.png`, `frontend/public/heroes/*` | AI-generated with ChatGPT (OpenAI); OpenAI's terms assign output rights to the user | Race tab hero per goal (triathlon, running, gym, mobility, general); credited as AI-generated |
