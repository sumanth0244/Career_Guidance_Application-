# SkillForge AI — Combined Build (Career Agent + Progress Agent + Developer Intelligence)

## Goal
Unify the two delivered SkillForge AI variants into a single application:
- **Developer Intelligence** module (GitHub REST + LinkedIn OAuth/OIDC) from `SkillForgeAI_Developer_Intelligence.zip`
- **Continuous Progress Agent** (GitHub + LinkedIn URL monitoring, background daemon) from `_workspace_skillforge-ai-progress.zip`
Both sit on top of the shared explainable career-agent core.

## 1. Merge
- [x] Base on Developer Intelligence variant (keeps `developer_agent.py`, `.env.example`, httpx/python-dotenv deps)
- [x] Overlay Continuous Progress files (`progress.py`, `Progress.jsx`, updated `engine.py`, `Intake.jsx`, `Results.jsx`, `ui.jsx`)
- [x] Merge `main.py`: progress lifespan + endpoints **and** developer router
- [x] Merge `App.jsx`: progress state/views **and** Developer Agent nav + view
- [x] Merge `api.js`: progress helpers **and** developer helpers
- [x] Merge `styles.css`: progress styles + developer styles
- [x] Merge `README.md`: both feature sections, architecture tree and API tables
- [x] Keep unified `requirements.txt` (httpx + python-dotenv retained)

## 2. Verify
- [x] `py_compile` all backend modules
- [x] `npm run build` frontend
- [x] Server health: progress monitor running
- [x] `/api/developer/status` responds
- [x] `/api/progress` responds
- [x] Full `/api/analyze` with GitHub link returns `progressId`
- [x] `/api/developer/analyze` route wired (rate-limit handled gracefully)
- [x] OpenAPI shows all 23 routes (core + developer + progress)
- [x] Playwright: landing, Developer Intelligence, intake, results, progress dashboards render

## 3. Deliver
- [x] Package combined project as zip
- [x] Attach screenshots and archive

## 4. Harden external-API failures (403 / 999)
- [x] GitHub 403 rate limit: in-memory last-good cache per handle
- [x] GitHub 403 rate limit: persisted last-good snapshot fallback across restarts
- [x] GitHub 403 with no history: honest `rate_limited` state + reset time + `GITHUB_TOKEN` hint
- [x] Developer Intelligence: cached analysis on 429, actionable message otherwise
- [x] LinkedIn 999 kept non-fatal (URL saved, ask for headline/connections)
- [x] Frontend: `cached` / `rate-limited` badges, stale notice, developer notice banner
- [x] `/api/health` exposes `githubTokenConfigured`
- [x] Unit checks for degraded, cached, persisted and developer fallbacks
- [x] Rebuild frontend and re-verify live endpoints
