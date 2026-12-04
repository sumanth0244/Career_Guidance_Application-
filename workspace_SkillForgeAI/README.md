# SkillForge AI

**An explainable AI career agent that turns your skills, certifications and constraints into a weighted skill-gap analysis, a dated week-by-week roadmap, and a narrated AI video brief.**

Built for **TECHSEIGE** (24-hour hackathon, team of 3–4, React + basic backend).

---

## The problem

Generic career advice fails for the same three reasons every time:

1. It is not **personal** — "learn Python and SQL" is not a plan.
2. It is not **practical** — no dates, no hours, no artefacts, no way to start on Monday.
3. It is not **explainable** — you cannot see why one skill was ranked above another, or whether the timeline was ever possible.

SkillForge AI is built around the opposite constraints. Every number is computed by a deterministic engine, every ranking has a published formula, and the agent is allowed to tell you that your timeline does not work.

---

## What it does

| Surface | What the user gets |
| --- | --- |
| **Intake** | A two-minute profile: target role, skills with honest levels, certifications, weekly hours, timeline, learning style. Autocomplete over a 68-skill taxonomy and 10 role rubrics. |
| **Live agent run** | A streamed trace of the agent loop — plan, parse, retrieve rubric, score gaps, prioritise, schedule, generate video, critique, reflect. Each step names its tool and duration. |
| **Readiness dashboard** | A weighted readiness score, projected score, coverage radar, strengths, near-misses, transferable skills and a feasibility verdict. |
| **Skill gaps** | Every requirement with current level, required level, weight, market demand, evidence type, confidence, hours and real free resources. Ranked by leverage, not alphabetically. |
| **Roadmap** | 3–4 phases with dated weeks, objectives, per-skill hours, a portfolio artefact per phase, a first-week checklist, a proof plan and interview drills. |
| **AI video brief** | A seven-scene storyboard generated from the plan, played in-browser with speech narration, captions, scene navigation and a downloadable script. |
| **Explainability** | The formula, a full weights table, evidence sources and reliability, assumptions, limitations, responsible-guidance notes and a confidence level. |
| **Grounded chat** | Q&A routed over the user's own analysis and roadmap, with citations and follow-up suggestions. Refuses salary predictions. |
| **Continuous progress agent** | The student adds a LinkedIn URL and a GitHub profile/repo at intake. A background monitor re-checks both sources, diffs each snapshot, and updates a live progress dashboard \u2014 score, verified skills, milestones, activity chart and a detected-changes timeline. |
| **Developer Intelligence** | A standalone GitHub + LinkedIn workspace. Fetches a public GitHub profile, repos, languages, topics and recent events via the official REST API, and optionally connects LinkedIn through OAuth 2.0 / OpenID Connect to combine both signals into explainable technology strengths and portfolio recommendations. |

---

## Architecture

```
frontend/  React 18 + Vite 5 (no UI framework, hand-built design system)
  src/
    App.jsx                 shell, view routing, SSE orchestration
    api.js                  fetch wrapper + SSE reader
    styles.css              design tokens, layout, print styles
    components/
      ui.jsx                icon set, ScoreRing, Radar, LevelBar, Badge, Stat
      VideoPlayer.jsx       storyboard player + SpeechSynthesis narration
      Chat.jsx              grounded chat
    views/
      Landing.jsx           marketing / explainer page
      Intake.jsx            profile builder with autocomplete
      AgentRun.jsx          live trace UI
      Results.jsx           dashboard, gaps, roadmap, video, explainability
      Progress.jsx          live progress dashboard for the continuous agent
      DeveloperIntelligence.jsx  GitHub + LinkedIn developer-intelligence view

backend/   FastAPI + Pydantic v2
  app/
    knowledge.py            68 skills, 10 role rubrics, levels, aliases
    engine.py               deterministic agent: normalize → score → plan → video → explain → trace
    progress.py             LinkedIn + GitHub collectors, scoring, diffing, store, monitor thread
    developer_agent.py      GitHub REST + LinkedIn OIDC developer-intelligence module
    main.py                 HTTP surface + SSE + static hosting
```

**Design choice: the "AI" is a deterministic agent, not an LLM call.** For a 24-hour demo this is a feature, not a shortcut:

- **Reproducible.** The same profile always produces the same plan, so a judge can re-run it.
- **Auditable.** Every score is arithmetic over a published rubric; there is no hallucinated requirement.
- **Offline.** No API key, no rate limit, no cost, no latency spike during a live demo.
- **Safe.** The engine cannot invent experience, certifications or salary promises.

The interface is deliberately shaped like an LLM agent — plan, tool calls, critic, reflection — so an LLM planner can be swapped in behind the same contract later (see *Extending*).

---

## The scoring model

Readiness is a weighted, capped average:

```
readiness = 100 × Σ(weight × min(1, current ÷ required)) ÷ Σ(weight)
```

- **Capped attainment** means extra strength in one skill cannot mask a missing core skill.
- **Weights** come from the role rubric (1.0 = core, 0.9 = strong, 0.6–0.7 = important, 0.4–0.5 = supporting).
- **Levels** map to `none 0.0 · beginner 0.35 · intermediate 0.65 · advanced 0.9 · expert 1.0`.
- **Certifications** lift a matching skill's floor to `0.65` but are labelled as *coverage*, not depth.

Gap priority:

```
priority = gap × weight × (0.6 + 0.08 × demand)
```

where `gap = max(0, required − current)` and `demand` is a 1–5 market signal per skill.

**Feasibility** compares `totalHours ÷ hoursPerWeek` with the user's stated timeline and returns `comfortable`, `tight` or `stretch` — with a sentence explaining the mismatch and what to cut.

**Confidence** is driven by evidence quality, not by the score: self-reported skills count least, then certifications, then projects, then work experience.

---

## Run it locally

Requirements: Python 3.11+, Node 18+.

```bash
# 1. backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2. frontend (dev, with proxy to :8000)
cd frontend
npm install
npm run dev            # http://localhost:5173

# or build once and let FastAPI serve it
npm run build          # then open http://localhost:8000
```

Or from the repo root:

```bash
./run.sh               # installs, builds and serves everything on :8000
```

---

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness, engine metadata, role/skill counts |
| `GET` | `/api/roles` | Role catalogue with rubrics for the intake form |
| `GET` | `/api/skills` | Skill catalogue for autocomplete |
| `GET` | `/api/demo-profile` | A realistic sample profile |
| `POST` | `/api/analyze` | Full agent run (synchronous JSON) |
| `POST` | `/api/agent/stream` | Same run as server-sent events (`step` … `result`, then `[DONE]`) |
| `POST` | `/api/chat` | Grounded Q&A over the latest plan |
| `POST` | `/api/replan` | Re-run with new hours / timeline |
| `POST` | `/api/progress/register` | Start tracking a student's GitHub + LinkedIn |
| `GET` | `/api/progress` | List every tracked student |
| `GET` | `/api/progress/monitor/status` | Background monitor health |
| `GET` | `/api/progress/{id}` | Latest snapshot, history and detected events |
| `POST` | `/api/progress/{id}/refresh` | Force an immediate re-check |
| `POST` | `/api/progress/{id}/tracking` | Pause or resume automatic tracking |
| `DELETE` | `/api/progress/{id}` | Stop tracking and delete the record |
| `GET` | `/api/progress/{id}/stream` | SSE stream of new snapshots |
| `GET` | `/api/developer/status` | Developer Intelligence integration configuration and connection status |
| `POST` | `/api/developer/analyze` | Analyze a GitHub username and optional connected LinkedIn profile |
| `GET` | `/api/developer/linkedin/connect` | Start LinkedIn OAuth (OIDC) |
| `GET` | `/api/developer/linkedin/callback` | OAuth callback and OIDC userinfo retrieval |
| `POST` | `/api/developer/linkedin/disconnect` | Disconnect the local LinkedIn session |

Example:

```bash
curl -X POST localhost:8000/api/analyze -H 'Content-Type: application/json' -d '{
  "name": "Aarav Mehta",
  "role": "data-scientist",
  "skills": [
    {"id": "python", "level": "intermediate", "evidence": "project"},
    {"id": "sql", "level": "beginner"},
    {"id": "statistics", "level": "beginner"}
  ],
  "certifications": ["Google Data Analytics"],
  "hoursPerWeek": 10,
  "weeks": 12
}'
```

---

## Continuous progress agent (LinkedIn + GitHub)

At intake the student can paste a **GitHub profile or repository URL** and a **LinkedIn profile URL**
(plus optional headline, connection count and recent-post count). When the agent run finishes, the
backend registers the student and a daemon thread starts watching those sources.

```
intake links ──► ProgressStore.register ──► ProgressMonitor (daemon thread)
                                              │  every PROGRESS_POLL_SECONDS
                                              ▼
                       fetch_github ──┐
                       fetch_linkedin ─┴─► build_snapshot ──► _diff_events ──► store + timeline
                                                                  │
                          React Progress.jsx ◄── GET /api/progress/{id} (poll 15s) / SSE
```

**What is collected**

- **GitHub** (public REST API, no third-party deps): profile, repositories, stars/forks, languages,
  topics, descriptions, licences, push events, pull requests and issues. From that it derives
  30/90-day commit counts, active days, a coding streak, an 8-week activity chart, and skill evidence
  mapped onto the same 68-skill taxonomy used by the roadmap engine. Set `GITHUB_TOKEN` to raise the
  anonymous 60-requests/hour limit.
- **LinkedIn**: there is no public API and unauthenticated reads return HTTP 999, so the agent is
  honest about it. It validates the URL, records the slug, and scores the student-supplied headline,
  connection count and post count. The UI labels the source **verified** when public metadata is
  readable and **restricted** otherwise \u2014 it never fabricates LinkedIn data.
- **Graceful degradation.** If GitHub returns HTTP 403 because the anonymous quota is exhausted,
  the agent never fails the request. It reuses the last good snapshot (in memory, then from the
  persisted store across restarts) and labels it **cached** with the reset time. With no prior
  snapshot it returns a clearly-labelled **rate-limited** state and an actionable hint to set
  `GITHUB_TOKEN` (5,000 req/hour instead of 60). LinkedIn HTTP 999 is treated as an expected
  restriction, not an error: the URL is saved and the UI asks for a headline or connection count.

**What the agent computes**

- A GitHub score (repository depth, stars, recent commits, consistency, collaboration, profile
  completeness) and a LinkedIn signal score, combined 80/20 into an overall progress score.
- Evidence coverage: how many of the target role's core skills are actually evidenced by repositories.
- Ten portfolio milestones (first repo, five repos, 10+ commits/30d, 7-day streak, 25+ stars, three
  languages, collaboration, LinkedIn connected, portfolio-ready).
- A diff against the previous snapshot that emits typed events \u2014 `commits`, `repo`, `stars`,
  `streak`, `skill`, `milestone`, `score` \u2014 which drive the live timeline and insights.
- Persistent history (JSON store, atomic writes, capped at `PROGRESS_MAX_SNAPSHOTS`) so progress is
  visible over time rather than recomputed from scratch.

**Configuration** (environment variables):

| Variable | Default | Meaning |
| --- | --- | --- |
| `GITHUB_TOKEN` | *(empty)* | Optional token for higher GitHub rate limits |
| `PROGRESS_POLL_SECONDS` | `300` | How often each tracked student is re-checked |
| `PROGRESS_MIN_FETCH_GAP` | `60` | Minimum gap between manual/forced fetches |
| `PROGRESS_MAX_SNAPSHOTS` | `60` | History depth kept per student |
| `PROGRESS_STORE` | `data/progress_store.json` | Where snapshots are persisted |

The dashboard can be paused/resumed, refreshed on demand, and polls every 15 seconds so new
snapshots appear without a reload. A "Track progress" button appears on the results page after a run.

---

## Mapping to the TECHSEIGE judging criteria

**Personalisation.** The plan is a function of the exact skill vector, certification list, target role, weekly hours and timeline. Change one input and the readiness score, gap ordering, phase boundaries, week dates, video narration and even the critic's warning all change. The demo makes this visible with the what-if sliders.

**Practical value.** Outputs are dated weeks, named free resources with hour estimates, a portfolio artefact per phase, a first-week checklist, a proof plan and interview drills. There is no "learn data science" anywhere in the output.

**Responsible & explainable guidance.** The formula, weights table, evidence sources, assumptions, limitations and confidence level are all on screen. The engine flags thin evidence, refuses salary predictions, states that it is a planning aid and not an employment guarantee, and never invents experience.

---

## Responsible AI notes

- **No salary or employment guarantees.** The chat explicitly refuses salary prediction and points to local market data instead.
- **Evidence is labelled.** A certification is not treated as proof of depth; self-reported levels lower confidence.
- **Thin input is surfaced, not smoothed over.** Low evidence produces `low confidence` and a note explaining what would raise it.
- **The critic can disagree with the user.** If the timeline cannot hold the work, the plan says `stretch` and recommends extending the timeline or raising hours rather than compressing the work silently.
- **Privacy.** No accounts, no database, no persistence. The profile is processed in memory per request. Nothing is sent to a third-party model in the default configuration.

---

## Limitations

- The rubric is curated from public job-posting patterns, not a live labour-market feed.
- Level labels are coarse; a real product would use calibrated assessments.
- The roadmap assumes linear weekly progress and does not model revision decay.
- The video is a generated storyboard with browser narration, not a rendered MP4. The script is exportable.
- Role coverage is 10 roles and 68 skills; the taxonomy is extensible but not exhaustive.

---

## Extending

The engine's contract is `run_agent(profile) -> {profile, role, analysis, roadmap, video, explainability, trace}`. To add an LLM planner:

1. Keep `analyze_gaps` and the rubric as the deterministic ground truth.
2. Let an LLM propose phase ordering or resource selection.
3. Validate its output against the rubric and reject any skill, weight or hour it invents.
4. Append the LLM's reasoning to `trace` as additional `thought` steps.

That preserves explainability while adding generative flexibility — the right trade-off for a guidance product.

---

## Team / credits

Built for TECHSEIGE. Frontend and backend are dependency-light by design: React + Vite, FastAPI + Pydantic, and a hand-written SVG icon set and chart layer. No UI kit, no chart library, no paid APIs.

---

## Developer Intelligence Agent (GitHub + LinkedIn)

The Developer Intelligence module adds a new **Developer Agent** view without replacing the existing career roadmap agent.

### Capabilities

- Fetches a GitHub public profile, up to 100 owned public repositories, repository language/topic metadata, and up to 100 recent public events using the official GitHub REST API.
- Derives explainable technology signals, public activity indicators, strengths and portfolio recommendations. These are evidence signals, not proof of proficiency.
- Supports LinkedIn member authorization using OAuth 2.0 / OpenID Connect (`openid profile email`). The available LinkedIn profile fields depend on the products and permissions enabled for the LinkedIn developer application.
- Combines the authorized LinkedIn profile with GitHub analysis in the dashboard. LinkedIn is optional; GitHub analysis works independently.

### Configure

1. Install the updated backend requirements: `pip install -r requirements.txt`.
2. Copy `backend/.env.example` to `backend/.env` and add credentials as needed.
3. For GitHub, optionally add a fine-grained read-only token as `GITHUB_TOKEN`. Public unauthenticated requests are rate-limited; an authenticated token raises the standard limit.
4. For LinkedIn, create an app at https://www.linkedin.com/developers/, enable **Sign In with LinkedIn using OpenID Connect**, and configure this exact redirect URL: `http://localhost:8000/api/developer/linkedin/callback`.
5. Fill `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET` in `backend/.env`. Keep secrets on the backend only.
6. Restart FastAPI and Vite. Open **Developer Agent** in the top navigation.

### New API routes

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/developer/status` | Integration configuration and connection status |
| POST | `/api/developer/analyze` | Analyze a GitHub username and optional connected LinkedIn profile |
| GET | `/api/developer/linkedin/connect` | Start LinkedIn OAuth |
| GET | `/api/developer/linkedin/callback` | OAuth callback and OIDC userinfo retrieval |
| POST | `/api/developer/linkedin/disconnect` | Disconnect the local LinkedIn session |

### Data and deployment notes

- GitHub activity uses the public events feed, which is a limited recent sample (not a complete contribution history). GitHub recommends webhooks rather than frequent polling for event-driven integrations.
- LinkedIn's generally available OpenID Connect permissions provide a basic authenticated profile. Arbitrary member profile, connection, feed and job data is not available to every app; additional products/partner approval may be required.
- This starter stores the LinkedIn token and OAuth session in process memory for local development. It is not production session storage and will be lost on restart. Before production, use a persistent shared session store, encrypt tokens at rest, use HTTPS and secure cookies, implement account ownership and deletion controls, and add a database and audit logging.
- Do not commit `.env` or share OAuth secrets. Add `backend/.env` to `.gitignore` before using Git.
