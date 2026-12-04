"""SkillForge AI — continuous progress agent.

The intake form asks a student for two public proof-of-work links:

  * a GitHub profile / repository URL
  * a LinkedIn profile URL

This module turns those links into a *living* progress record. A background
monitor re-polls the sources on an interval, diffs each snapshot against the
previous one, and writes detected changes (new commits, new repos, new skill
evidence, milestones reached) into the student's timeline.

Design notes
------------
* **No hard third-party dependency.** GitHub is read through the public REST
  API with ``urllib``. Set ``GITHUB_TOKEN`` to lift the 60 req/hour anonymous
  limit. Every call is cached and rate-limited so a demo never burns the quota.
* **Honest about LinkedIn.** LinkedIn has no public read API and blocks
  unauthenticated scraping. We validate the URL, optionally read public
  OpenGraph metadata once, and otherwise ask the student for a headline /
  connection count. The UI shows the verification status instead of pretending.
* **Deterministic scoring.** Progress is a published formula, not a black box.
* **Persistent.** The store is a JSON file so progress survives restarts.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .knowledge import ROLES, SKILLS, skill_name

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------

GITHUB_API = "https://api.github.com"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
POLL_SECONDS = max(60, int(os.getenv("PROGRESS_POLL_SECONDS", "300")))
MIN_FETCH_GAP = max(30, int(os.getenv("PROGRESS_MIN_FETCH_GAP", "60")))
LINKEDIN_RECHECK_HOURS = int(os.getenv("LINKEDIN_RECHECK_HOURS", "24"))
MAX_SNAPSHOTS = int(os.getenv("PROGRESS_MAX_SNAPSHOTS", "60"))
MAX_EVENTS = 120
USER_AGENT = "SkillForge-AI-ProgressAgent/1.0 (+https://skillforge.ai)"

ROOT = Path(__file__).resolve().parents[2]
STORE_PATH = Path(
    os.getenv(
        "PROGRESS_STORE",
        "/tmp/progress_store.json" if os.getenv("VERCEL") else str(ROOT / "data" / "progress_store.json"),
    )
)

# Keyword -> canonical skill id. Used to read evidence out of repo names,
# topics and descriptions in addition to the primary language.
TECH_KEYWORDS: dict[str, str] = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "react": "react",
    "reactjs": "react",
    "nextjs": "nextjs",
    "next.js": "nextjs",
    "vue": "javascript",
    "angular": "typescript",
    "node": "nodejs",
    "nodejs": "nodejs",
    "express": "nodejs",
    "fastapi": "fastapi",
    "flask": "python",
    "django": "python",
    "sql": "sql",
    "postgres": "databases",
    "postgresql": "databases",
    "mysql": "databases",
    "mongodb": "databases",
    "redis": "caching",
    "kafka": "caching",
    "rabbitmq": "caching",
    "rest": "rest-api",
    "api": "rest-api",
    "graphql": "rest-api",
    "docker": "docker",
    "kubernetes": "kubernetes",
    "k8s": "kubernetes",
    "terraform": "terraform",
    "aws": "cloud",
    "azure": "cloud",
    "gcp": "cloud",
    "linux": "linux",
    "bash": "bash",
    "shell": "bash",
    "ci": "ci-cd",
    "github-actions": "ci-cd",
    "jenkins": "ci-cd",
    "prometheus": "monitoring",
    "grafana": "monitoring",
    "pandas": "pandas",
    "numpy": "pandas",
    "statistics": "statistics",
    "matplotlib": "data-viz",
    "plotly": "data-viz",
    "d3": "data-viz",
    "tableau": "bi-tools",
    "powerbi": "bi-tools",
    "spark": "spark",
    "pyspark": "spark",
    "airflow": "etl",
    "etl": "etl",
    "scikit": "scikit-learn",
    "sklearn": "scikit-learn",
    "machine-learning": "scikit-learn",
    "ml": "scikit-learn",
    "deep-learning": "deep-learning",
    "pytorch": "pytorch",
    "tensorflow": "deep-learning",
    "keras": "deep-learning",
    "nlp": "nlp",
    "llm": "llm-apps",
    "langchain": "llm-apps",
    "openai": "llm-apps",
    "mlops": "mlops",
    "mlflow": "mlops",
    "html": "html-css",
    "css": "html-css",
    "tailwind": "html-css",
    "figma": "figma",
    "jest": "testing-frontend",
    "vitest": "testing-frontend",
    "cypress": "testing-frontend",
    "playwright": "testing-frontend",
    "pytest": "testing-backend",
    "unittest": "testing-backend",
    "security": "security-fundamentals",
    "cryptography": "cryptography",
    "docs": "technical-writing",
    "documentation": "technical-writing",
}

LANGUAGE_SKILL = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "java": "java",
    "go": "go",
    "r": "r",
    "shell": "bash",
    "bash": "bash",
    "html": "html-css",
    "css": "html-css",
    "scss": "html-css",
    "jupyter notebook": "pandas",
    "sql": "sql",
    "dockerfile": "docker",
    "hcl": "terraform",
}

# ---------------------------------------------------------------------------
# tiny HTTP helper
# ---------------------------------------------------------------------------


class FetchError(Exception):
    def __init__(self, status: int, message: str, retry_after: int | None = None, headers: dict | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after
        self.headers = headers or {}

    @property
    def reset_at(self) -> datetime | None:
        """GitHub's X-RateLimit-Reset is a unix timestamp (seconds)."""
        raw = self.headers.get("X-RateLimit-Reset") or self.headers.get("x-ratelimit-reset")
        if not raw:
            return None
        try:
            return datetime.fromtimestamp(int(raw), tz=timezone.utc)
        except (TypeError, ValueError):
            return None

    @property
    def rate_limited(self) -> bool:
        remaining = self.headers.get("X-RateLimit-Remaining") or self.headers.get("x-ratelimit-remaining")
        return self.status == 403 and (remaining in (None, "0") or "rate limit" in str(self).lower())


def _http_json(url: str, *, headers: dict | None = None, timeout: int = 15) -> tuple[dict | list, dict]:
    req_headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        req_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return (json.loads(raw) if raw else {}), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        body = ""
        try:
            body = exc.read().decode("utf-8", "replace")[:200]
        except Exception:  # pragma: no cover
            pass
        raise FetchError(
            exc.code,
            f"HTTP {exc.code}: {body}",
            int(retry_after) if retry_after else None,
            dict(exc.headers) if exc.headers else None,
        ) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise FetchError(0, f"network error: {exc}") from exc


def _http_text(url: str, timeout: int = 8) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; SkillForgeBot/1.0)", "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(120_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception:  # pragma: no cover - network is best effort
        return 0, ""


# ---------------------------------------------------------------------------
# link parsing
# ---------------------------------------------------------------------------


def parse_github(value: str | None) -> str | None:
    """Accept a full profile/repo URL or a bare handle and return the owner."""
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = re.sub(r"^https?://", "", text, flags=re.I)
    text = re.sub(r"^www\.", "", text, flags=re.I).strip("/")
    if "github.com" in text.lower():
        tail = re.split(r"github\.com", text, flags=re.I, maxsplit=1)[1].strip("/")
        owner = tail.split("/")[0].split("?")[0].split("#")[0]
    else:
        owner = text.split("/")[0]
    owner = re.sub(r"[^A-Za-z0-9-]", "", owner)
    return owner or None


def parse_github_repo(value: str | None) -> str | None:
    """If the student pasted a repo URL, return ``owner/repo``."""
    if not value:
        return None
    text = re.sub(r"^https?://", "", str(value).strip(), flags=re.I)
    text = re.sub(r"^www\.", "", text, flags=re.I).strip("/")
    if "github.com" not in text.lower():
        return None
    tail = re.split(r"github\.com", text, flags=re.I, maxsplit=1)[1].strip("/")
    parts = [p for p in tail.split("/") if p]
    if len(parts) >= 2:
        return f"{parts[0]}/{parts[1].replace('.git', '')}"
    return None


def parse_linkedin(value: str | None) -> dict | None:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    lowered = text.lower()
    if "linkedin.com" in lowered:
        tail = re.split(r"linkedin\.com", text, flags=re.I, maxsplit=1)[1]
        tail = tail.split("?")[0].split("#")[0].strip("/")
        parts = [p for p in tail.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"in", "company", "school"}:
            return {"kind": parts[0], "slug": parts[1], "url": f"https://www.linkedin.com/{parts[0]}/{parts[1]}"}
        return None
    slug = re.sub(r"[^A-Za-z0-9\-_%]", "", text).strip("-")
    if not slug:
        return None
    return {"kind": "in", "slug": slug, "url": f"https://www.linkedin.com/in/{slug}"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# GitHub collection
# ---------------------------------------------------------------------------


def _level_from_strength(strength: float) -> tuple[float, str]:
    if strength >= 0.85:
        return 0.9, "Advanced"
    if strength >= 0.6:
        return 0.65, "Intermediate"
    if strength >= 0.3:
        return 0.35, "Beginner"
    return 0.2, "Early"


def _collect_skill_evidence(repos: list[dict], push_events: list[dict]) -> list[dict]:
    """Map repositories + events onto the canonical skill taxonomy."""
    hits: dict[str, dict] = {}
    commits_by_repo = Counter()
    for event in push_events:
        repo = (event.get("repo") or {}).get("name")
        if repo:
            commits_by_repo[repo] += int((event.get("payload") or {}).get("size") or 0)

    def add(sid: str | None, repo: str, weight: float, why: str):
        if not sid or sid not in SKILLS:
            return
        entry = hits.setdefault(sid, {"id": sid, "name": skill_name(sid), "repos": set(), "weight": 0.0, "why": set()})
        entry["repos"].add(repo)
        entry["weight"] += weight
        entry["why"].add(why)

    for repo in repos:
        name = repo.get("name") or ""
        full = repo.get("full_name") or name
        language = (repo.get("language") or "").lower()
        topics = [str(t).lower() for t in (repo.get("topics") or [])]
        haystack = " ".join([name.lower(), (repo.get("description") or "").lower(), *topics])
        commits = commits_by_repo.get(full, 0)

        if language in LANGUAGE_SKILL:
            add(LANGUAGE_SKILL[language], full, 1.0 + min(commits, 40) / 20.0, f"{repo.get('language')} code")

        for keyword, sid in TECH_KEYWORDS.items():
            if re.search(r"(^|[^a-z0-9])" + re.escape(keyword) + r"([^a-z0-9]|$)", haystack):
                add(sid, full, 0.6, f"repo mentions {keyword}")

        # Every repo is evidence of git/GitHub practice.
        add("git", full, 0.4, "public repository")

    results = []
    for sid, entry in hits.items():
        repo_count = len(entry["repos"])
        strength = min(1.0, 0.18 * repo_count + 0.10 * math.log1p(entry["weight"] * 3) + (0.12 if repo_count >= 3 else 0))
        level, label = _level_from_strength(strength)
        confidence = "high" if repo_count >= 3 or entry["weight"] >= 4 else "medium" if repo_count >= 2 else "low"
        results.append(
            {
                "id": sid,
                "name": entry["name"],
                "level": level,
                "levelLabel": label,
                "confidence": confidence,
                "repoCount": repo_count,
                "repos": sorted(entry["repos"])[:6],
                "sources": sorted(entry["why"])[:4],
                "strength": round(strength, 2),
            }
        )
    results.sort(key=lambda s: (s["strength"], s["repoCount"]), reverse=True)
    return results


# Last successful snapshot per handle. Keeps the demo alive when the anonymous
# GitHub quota (60 req/hour/IP) is exhausted mid-session.
_GITHUB_CACHE: dict[str, dict] = {}


def _rate_limit_message(exc: FetchError) -> str:
    reset = exc.reset_at
    when = reset.strftime("%H:%M UTC") if reset else "shortly"
    hint = (
        "This demo is using GitHub's anonymous quota (60 requests/hour/IP). "
        f"The limit resets around {when}. Set GITHUB_TOKEN in backend/.env to raise it to 5,000/hour."
    )
    if reset:
        minutes = max(0, int((reset - _now()).total_seconds() // 60))
        hint = (
            f"GitHub's anonymous quota is exhausted; it resets in about {minutes} min ({when}). "
            "Set GITHUB_TOKEN in backend/.env to raise the limit to 5,000 requests/hour."
        )
    return hint


def _cached_github(handle: str, exc: FetchError) -> dict | None:
    cached = _GITHUB_CACHE.get(handle.lower())
    if not cached:
        return None
    stale = copy.deepcopy(cached)
    stale.update(
        {
            "connected": True,
            "status": "cached",
            "rateLimited": True,
            "stale": True,
            "error": None,
            "message": (
                f"GitHub is rate-limiting this IP, so this is the last snapshot from "
                f"{stale.get('fetchedAt')}. {_rate_limit_message(exc)}"
            ),
            "retryAfter": exc.retry_after,
            "resetAt": _iso(exc.reset_at) if exc.reset_at else None,
        }
    )
    return stale


def _degraded_github(handle: str, exc: FetchError) -> dict:
    """Honest, non-fatal placeholder when we have never fetched this handle."""
    return {
        "connected": False,
        "status": "rate_limited",
        "handle": handle,
        "profileUrl": f"https://github.com/{handle}",
        "fetchedAt": _iso(_now()),
        "error": None,
        "rateLimited": True,
        "stale": False,
        "message": _rate_limit_message(exc),
        "retryAfter": exc.retry_after,
        "resetAt": _iso(exc.reset_at) if exc.reset_at else None,
        "score": 0,
        "metrics": {},
        "skills": [],
        "activity": [],
        "languages": [],
        "recentRepos": [],
    }


def fetch_github(handle: str) -> dict:
    """Collect a public GitHub snapshot. Returns a dict, never raises."""
    started = time.time()
    base = {
        "connected": False,
        "handle": handle,
        "profileUrl": f"https://github.com/{handle}",
        "fetchedAt": _iso(_now()),
        "error": None,
        "rateLimited": False,
    }
    try:
        user, _ = _http_json(f"{GITHUB_API}/users/{urllib.parse.quote(handle)}")
    except FetchError as exc:
        if exc.rate_limited:
            return _cached_github(handle, exc) or _degraded_github(handle, exc)
        base["error"] = "Profile not found" if exc.status == 404 else str(exc)
        base["status"] = "not_found" if exc.status == 404 else "error"
        return base

    repos: list[dict] = []
    try:
        raw_repos, _ = _http_json(f"{GITHUB_API}/users/{urllib.parse.quote(handle)}/repos?per_page=100&sort=updated&type=owner")
        if isinstance(raw_repos, list):
            repos = raw_repos
    except FetchError as exc:
        if exc.rate_limited:
            base["rateLimited"] = True
            base["message"] = _rate_limit_message(exc)
        else:
            base["error"] = f"Repositories unavailable: {exc}"

    events: list[dict] = []
    try:
        raw_events, _ = _http_json(f"{GITHUB_API}/users/{urllib.parse.quote(handle)}/events/public?per_page=100")
        if isinstance(raw_events, list):
            events = raw_events
    except FetchError as exc:
        if exc.rate_limited:
            base["rateLimited"] = True
            base["message"] = base.get("message") or _rate_limit_message(exc)
        else:
            base["error"] = base["error"] or f"Activity unavailable: {exc}"

    now = _now()
    since_30 = now - timedelta(days=30)
    since_90 = now - timedelta(days=90)

    push_events = [e for e in events if e.get("type") == "PushEvent"]
    commits_30 = 0
    commits_90 = 0
    active_days: set[str] = set()
    for event in events:
        created = _parse_dt(event.get("created_at"))
        if not created:
            continue
        if created >= since_90:
            active_days.add(created.date().isoformat())
        if event.get("type") == "PushEvent":
            size = int((event.get("payload") or {}).get("size") or 0)
            if created >= since_30:
                commits_30 += size
            if created >= since_90:
                commits_90 += size

    # streak: consecutive active days ending today or yesterday
    streak = 0
    cursor = now.date()
    if cursor.isoformat() not in active_days and (cursor - timedelta(days=1)).isoformat() in active_days:
        cursor = cursor - timedelta(days=1)
    while cursor.isoformat() in active_days:
        streak += 1
        cursor -= timedelta(days=1)

    # last 8 weekly activity buckets
    activity = []
    for i in range(7, -1, -1):
        start = now - timedelta(weeks=i + 1)
        end = now - timedelta(weeks=i)
        count = 0
        for event in push_events:
            created = _parse_dt(event.get("created_at"))
            if created and start <= created < end:
                count += int((event.get("payload") or {}).get("size") or 0)
        activity.append({"label": f"W-{i}" if i else "This wk", "commits": count, "start": start.date().isoformat()})

    languages = Counter((r.get("language") or "") for r in repos if r.get("language"))
    stars = sum(int(r.get("stargazers_count") or 0) for r in repos)
    forks = sum(int(r.get("forks_count") or 0) for r in repos)
    prs = sum(1 for e in events if e.get("type") == "PullRequestEvent" and (e.get("payload") or {}).get("action") == "opened")
    issues = sum(1 for e in events if e.get("type") == "IssuesEvent" and (e.get("payload") or {}).get("action") == "opened")
    described = sum(1 for r in repos if (r.get("description") or "").strip())
    licensed = sum(1 for r in repos if r.get("license"))
    with_topics = sum(1 for r in repos if r.get("topics"))

    last_push = None
    for repo in repos:
        pushed = _parse_dt(repo.get("pushed_at"))
        if pushed and (last_push is None or pushed > last_push):
            last_push = pushed
    days_since_push = (now - last_push).days if last_push else None

    profile_fields = [user.get("name"), user.get("bio"), user.get("blog"), user.get("company"), user.get("location"), user.get("avatar_url")]
    profile_completeness = round(sum(1 for f in profile_fields if f) / len(profile_fields) * 100)

    # ---- score (published formula, max 100) --------------------------------
    repo_depth = min(len(repos), 20) / 20 * 20
    star_score = min(math.log1p(stars) / math.log1p(100), 1.0) * 15
    commit_score = min(commits_30, 60) / 60 * 25
    consistency = min(len(active_days), 15) / 15 * 20
    collaboration = min(prs + issues, 10) / 10 * 10
    completeness = profile_completeness / 100 * 10
    score = round(repo_depth + star_score + commit_score + consistency + collaboration + completeness)

    skills = _collect_skill_evidence(repos, push_events)
    recent_repos = sorted(
        [
            {
                "name": r.get("name"),
                "fullName": r.get("full_name"),
                "url": r.get("html_url"),
                "description": r.get("description"),
                "language": r.get("language"),
                "stars": r.get("stargazers_count") or 0,
                "forks": r.get("forks_count") or 0,
                "topics": r.get("topics") or [],
                "updatedAt": r.get("pushed_at"),
                "createdAt": r.get("created_at"),
            }
            for r in repos
        ],
        key=lambda r: r.get("updatedAt") or "",
        reverse=True,
    )[:12]

    base.update(
        {
            "connected": True,
            "status": "connected",
            "name": user.get("name") or handle,
            "bio": user.get("bio") or "",
            "company": user.get("company") or "",
            "location": user.get("location") or "",
            "blog": user.get("blog") or "",
            "avatar": user.get("avatar_url") or "",
            "followers": user.get("followers") or 0,
            "following": user.get("following") or 0,
            "publicRepos": user.get("public_repos") or len(repos),
            "createdAt": user.get("created_at"),
            "score": score,
            "scoreParts": {
                "repositoryDepth": round(repo_depth, 1),
                "stars": round(star_score, 1),
                "recentCommits": round(commit_score, 1),
                "consistency": round(consistency, 1),
                "collaboration": round(collaboration, 1),
                "profileCompleteness": round(completeness, 1),
            },
            "metrics": {
                "repos": len(repos),
                "stars": stars,
                "forks": forks,
                "followers": user.get("followers") or 0,
                "commits30": commits_30,
                "commits90": commits_90,
                "activeDays30": len([d for d in active_days if d >= since_30.date().isoformat()]),
                "activeDays90": len(active_days),
                "streak": streak,
                "pullRequests": prs,
                "issues": issues,
                "languages": len(languages),
                "describedRepos": described,
                "licensedRepos": licensed,
                "topicsRepos": with_topics,
                "daysSincePush": days_since_push,
                "profileCompleteness": profile_completeness,
            },
            "languages": [{"name": k, "repos": v} for k, v in languages.most_common(10)],
            "activity": activity,
            "skills": skills,
            "recentRepos": recent_repos,
            "lastPush": _iso(last_push) if last_push else None,
            "durationMs": round((time.time() - started) * 1000),
        }
    )
    if not base.get("rateLimited"):
        _GITHUB_CACHE[handle.lower()] = copy.deepcopy(base)
    return base


# ---------------------------------------------------------------------------
# LinkedIn collection
# ---------------------------------------------------------------------------

_LINKEDIN_CACHE: dict[str, dict] = {}


def fetch_linkedin(meta: dict | None, extra: dict | None = None) -> dict:
    """Validate a LinkedIn URL and read what public metadata we legally can.

    LinkedIn returns HTTP 999 to unauthenticated bots. We surface that as
    ``restricted`` rather than failing, and let the student supply a headline /
    connection count so the signal is not silently lost.
    """
    extra = extra or {}
    if not meta:
        return {
            "connected": False,
            "status": "missing",
            "score": 0,
            "verified": False,
            "message": "No LinkedIn URL supplied.",
            "signals": [],
        }

    slug = meta["slug"]
    cache_key = f"{meta['kind']}:{slug}"
    cached = _LINKEDIN_CACHE.get(cache_key)
    cached_at = _parse_dt(cached.get("checkedAt")) if cached else None
    fresh = bool(cached_at) and (_now() - cached_at).total_seconds() < LINKEDIN_RECHECK_HOURS * 3600
    if fresh:
        page = cached
    else:
        status_code, html = _http_text(meta["url"])
        title = ""
        description = ""
        if status_code == 200 and html:
            match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
            if match:
                title = re.sub(r"\s+", " ", match.group(1)).strip()[:180]
            match = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']', html, re.I | re.S)
            if match:
                description = re.sub(r"\s+", " ", match.group(1)).strip()[:240]
        page = {
            "checkedAt": _iso(_now()),
            "httpStatus": status_code,
            "title": title,
            "description": description,
            "restricted": status_code in (999, 403, 401) or (status_code == 200 and not title),
        }
        _LINKEDIN_CACHE[cache_key] = page

    headline = (extra.get("headline") or "").strip()[:160]
    connections = extra.get("connections")
    posts = extra.get("posts")
    try:
        connections = int(connections) if connections not in (None, "") else None
    except (TypeError, ValueError):
        connections = None
    try:
        posts = int(posts) if posts not in (None, "") else None
    except (TypeError, ValueError):
        posts = None

    scraped_title = page.get("title") or ""
    signals = []
    score = 20  # valid profile URL
    signals.append({"key": "url", "label": "Public profile URL", "value": meta["url"], "points": 20, "ok": True})
    if headline or scraped_title:
        score += 15
        signals.append({"key": "headline", "label": "Professional headline", "value": headline or scraped_title, "points": 15, "ok": True})
    else:
        signals.append({"key": "headline", "label": "Professional headline", "value": "not provided", "points": 0, "ok": False})
    if connections is not None:
        pts = 5 if connections < 50 else 12 if connections < 200 else 20 if connections < 500 else 25
        score += pts
        signals.append({"key": "connections", "label": "Connections", "value": connections, "points": pts, "ok": True})
    else:
        signals.append({"key": "connections", "label": "Connections", "value": "not provided", "points": 0, "ok": False})
    if posts is not None:
        pts = 5 if posts < 3 else 12 if posts < 10 else 20
        score += pts
        signals.append({"key": "posts", "label": "Recent posts / articles", "value": posts, "points": pts, "ok": True})
    else:
        signals.append({"key": "posts", "label": "Recent posts / articles", "value": "not provided", "points": 0, "ok": False})

    verified = bool(scraped_title) and not page.get("restricted")
    status = "verified" if verified else "restricted"
    message = (
        "Public profile metadata read successfully."
        if verified
        else "LinkedIn blocks unauthenticated reads (HTTP 999). URL saved; add a headline or connection count to strengthen this signal."
    )
    return {
        "connected": True,
        "status": status,
        "verified": verified,
        "slug": slug,
        "kind": meta["kind"],
        "url": meta["url"],
        "headline": headline or scraped_title,
        "connections": connections,
        "posts": posts,
        "score": min(score, 100),
        "signals": signals,
        "message": message,
        "checkedAt": page.get("checkedAt"),
        "httpStatus": page.get("httpStatus"),
    }


# ---------------------------------------------------------------------------
# progress scoring
# ---------------------------------------------------------------------------


def _milestones(github: dict, linkedin: dict, skills: list[dict]) -> list[dict]:
    m = github.get("metrics") or {}
    items = [
        ("github-connected", "GitHub connected", bool(github.get("connected")), github.get("handle") or "add a profile"),
        ("first-repo", "First public repository", (m.get("repos") or 0) >= 1, f"{m.get('repos', 0)} repos"),
        ("five-repos", "Portfolio of 5 repositories", (m.get("repos") or 0) >= 5, f"{m.get('repos', 0)} repos"),
        ("commits-30", "10+ commits in the last 30 days", (m.get("commits30") or 0) >= 10, f"{m.get('commits30', 0)} commits"),
        ("streak-7", "7-day coding streak", (m.get("streak") or 0) >= 7, f"{m.get('streak', 0)}-day streak"),
        ("stars-25", "25+ stars earned", (m.get("stars") or 0) >= 25, f"{m.get('stars', 0)} stars"),
        ("three-languages", "Three or more languages", (m.get("languages") or 0) >= 3, f"{m.get('languages', 0)} languages"),
        ("collaboration", "Opened a pull request or issue", (m.get("pullRequests") or 0) + (m.get("issues") or 0) >= 1, "collaboration signal"),
        ("linkedin-connected", "LinkedIn profile connected", bool(linkedin.get("connected")), linkedin.get("status", "missing")),
        ("portfolio-ready", "Portfolio-ready evidence", (m.get("repos") or 0) >= 5 and len(skills) >= 4 and (m.get("commits30") or 0) >= 5, "repos + skills + recent commits"),
    ]
    return [{"id": i, "label": label, "done": bool(done), "detail": detail} for i, label, done, detail in items]


def _evidence_coverage(role: str | None, skills: list[dict]) -> dict:
    required = ROLES.get(role or "", {}).get("required", {})
    if not required:
        return {"required": 0, "evidenced": 0, "pct": 0, "skills": []}
    evidenced = [s for s in skills if s["id"] in required]
    return {
        "required": len(required),
        "evidenced": len(evidenced),
        "pct": round(len(evidenced) / len(required) * 100),
        "skills": [s["id"] for s in evidenced],
    }


def _overall(github: dict, linkedin: dict) -> int:
    gh = github.get("score") or 0
    li = linkedin.get("score") or 0
    if github.get("connected") and linkedin.get("connected"):
        return round(gh * 0.8 + li * 0.2)
    if github.get("connected"):
        return round(gh)
    if linkedin.get("connected"):
        return round(li * 0.6)
    return 0


def _diff_events(prev: dict | None, cur: dict) -> list[dict]:
    """Human-readable changes between two snapshots."""
    if not prev:
        return [
            {
                "type": "baseline",
                "label": "Baseline captured",
                "detail": f"Started tracking {cur['github'].get('handle') or 'profile'} at {cur['progress']['overall']}/100.",
                "at": cur["takenAt"],
            }
        ]
    events: list[dict] = []
    pg = prev.get("github") or {}
    cg = cur.get("github") or {}
    pm = pg.get("metrics") or {}
    cm = cg.get("metrics") or {}
    at = cur["takenAt"]

    commit_delta = (cm.get("commits30") or 0) - (pm.get("commits30") or 0)
    if commit_delta > 0:
        events.append({"type": "commits", "label": f"+{commit_delta} commit{'s' if commit_delta != 1 else ''}", "detail": "New public pushes detected in the last 30 days.", "at": at})
    repo_delta = (cm.get("repos") or 0) - (pm.get("repos") or 0)
    if repo_delta > 0:
        events.append({"type": "repo", "label": f"+{repo_delta} repositor{'ies' if repo_delta != 1 else 'y'}", "detail": "A new public repository appeared on the profile.", "at": at})
    star_delta = (cm.get("stars") or 0) - (pm.get("stars") or 0)
    if star_delta > 0:
        events.append({"type": "stars", "label": f"+{star_delta} star{'s' if star_delta != 1 else ''}", "detail": "The community engaged with the student's work.", "at": at})
    streak_delta = (cm.get("streak") or 0) - (pm.get("streak") or 0)
    if streak_delta > 0:
        events.append({"type": "streak", "label": f"Streak +{streak_delta} day{'s' if streak_delta != 1 else ''}", "detail": f"Now a {cm.get('streak')}-day public coding streak.", "at": at})

    prev_skills = {s["id"]: s for s in prev.get("skills") or []}
    for skill in cur.get("skills") or []:
        old = prev_skills.get(skill["id"])
        if not old:
            events.append({"type": "skill", "label": f"New evidence: {skill['name']}", "detail": f"Detected in {skill['repoCount']} repo(s) — {', '.join(skill['sources'][:2])}.", "at": at})
        elif skill["level"] > old.get("level", 0) + 0.01:
            events.append({"type": "skill", "label": f"{skill['name']} levelled up", "detail": f"{old.get('levelLabel', 'Early')} → {skill['levelLabel']}.", "at": at})

    prev_done = {m["id"] for m in prev.get("progress", {}).get("milestones", []) if m.get("done")}
    for milestone in cur["progress"]["milestones"]:
        if milestone["done"] and milestone["id"] not in prev_done:
            events.append({"type": "milestone", "label": f"Milestone: {milestone['label']}", "detail": milestone["detail"], "at": at})

    score_delta = cur["progress"]["overall"] - prev["progress"]["overall"]
    if score_delta != 0:
        events.append(
            {
                "type": "score",
                "label": f"Progress {'+' if score_delta > 0 else ''}{score_delta}",
                "detail": f"Overall progress moved from {prev['progress']['overall']} to {cur['progress']['overall']}/100.",
                "at": at,
            }
        )
    return events


def _insights(github: dict, linkedin: dict, coverage: dict, events: list[dict]) -> list[str]:
    out: list[str] = []
    m = github.get("metrics") or {}
    if not github.get("connected"):
        out.append("GitHub is not connected yet — add a public profile URL so the agent can verify code evidence.")
    else:
        if (m.get("commits30") or 0) == 0:
            out.append("No public commits in the last 30 days. A small weekly push keeps the progress signal alive.")
        else:
            out.append(f"{m.get('commits30')} public commits in the last 30 days across {m.get('activeDays30')} active days.")
        if (m.get("streak") or 0) >= 3:
            out.append(f"A {m.get('streak')}-day streak is building — consistency is the strongest predictor in this model.")
        if (m.get("describedRepos") or 0) < (m.get("repos") or 0):
            out.append("Some repositories have no description. Recruiters and this agent both read them as unfinished.")
        if (m.get("licensedRepos") or 0) == 0 and (m.get("repos") or 0) > 0:
            out.append("No repository has a license yet — adding one signals that the work is meant to be used.")
    if linkedin.get("status") == "restricted":
        out.append("LinkedIn public data is restricted to bots. The URL is saved; add a headline or connection count to make the signal verifiable.")
    elif linkedin.get("connected"):
        out.append("LinkedIn profile connected and readable.")
    if coverage.get("required"):
        out.append(f"GitHub evidence covers {coverage['evidenced']}/{coverage['required']} core skills for this role ({coverage['pct']}%).")
    if events:
        out.append(f"{len(events)} change(s) detected since the last check.")
    return out[:6]


def build_snapshot(profile: dict, github: dict, linkedin: dict, previous: dict | None, source: str) -> dict:
    skills = github.get("skills") or []
    coverage = _evidence_coverage(profile.get("role"), skills)
    overall = _overall(github, linkedin)
    milestones = _milestones(github, linkedin, skills)
    baseline = (previous or {}).get("progress", {}).get("baselineOverall")
    if baseline is None:
        baseline = overall
    prev_overall = (previous or {}).get("progress", {}).get("overall", overall)
    delta = overall - baseline
    trend = "up" if overall > prev_overall else "down" if overall < prev_overall else "flat"
    readiness = profile.get("readiness")
    readiness_delta = None
    if isinstance(readiness, (int, float)):
        readiness_delta = round(overall - baseline)

    snapshot = {
        "takenAt": _iso(_now()),
        "source": source,
        "github": github,
        "linkedin": linkedin,
        "skills": skills,
        "progress": {
            "overall": overall,
            "baselineOverall": baseline,
            "delta": delta,
            "trend": trend,
            "previousOverall": prev_overall,
            "githubScore": github.get("score") or 0,
            "linkedinScore": linkedin.get("score") or 0,
            "readiness": readiness,
            "readinessDelta": readiness_delta,
            "evidenceCoverage": coverage,
            "milestones": milestones,
            "milestonesDone": sum(1 for m in milestones if m["done"]),
            "milestonesTotal": len(milestones),
        },
    }
    events = _diff_events(previous, snapshot)
    snapshot["events"] = events
    snapshot["progress"]["insights"] = _insights(github, linkedin, coverage, events)
    return snapshot


# ---------------------------------------------------------------------------
# persistent store
# ---------------------------------------------------------------------------


class ProgressStore:
    def __init__(self, path: Path = STORE_PATH):
        self.path = path
        self._lock = threading.RLock()
        self._data: dict = {"students": {}}
        self._load()

    # -- persistence -------------------------------------------------------
    def _load(self):
        try:
            if self.path.exists():
                self._data = json.loads(self.path.read_text("utf-8"))
                self._data.setdefault("students", {})
        except Exception:
            self._data = {"students": {}}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2, default=str), "utf-8")
            tmp.replace(self.path)
        except Exception:
            pass  # persistence is best-effort; the in-memory store still works

    # -- identity ----------------------------------------------------------
    @staticmethod
    def make_id(name: str, github: str | None, linkedin: str | None) -> str:
        seed = f"{(github or '').lower()}|{(linkedin or '').lower()}|{(name or '').lower()}"
        digest = hashlib.sha1(seed.encode()).hexdigest()[:8]
        slug = re.sub(r"[^a-z0-9]+", "-", (name or "student").lower()).strip("-")[:24] or "student"
        return f"{slug}-{digest}"

    # -- CRUD --------------------------------------------------------------
    def register(self, payload: dict) -> dict:
        with self._lock:
            name = (payload.get("name") or "Student").strip()[:60]
            gh_handle = parse_github(payload.get("github"))
            li_meta = parse_linkedin(payload.get("linkedin"))
            sid = payload.get("id") or self.make_id(name, gh_handle, li_meta["slug"] if li_meta else None)
            existing = self._data["students"].get(sid)
            record = existing or {
                "id": sid,
                "name": name,
                "createdAt": _iso(_now()),
                "snapshots": [],
                "events": [],
                "checks": 0,
            }
            record.update(
                {
                    "name": name,
                    "github": gh_handle,
                    "githubInput": payload.get("github") or "",
                    "githubRepo": parse_github_repo(payload.get("github")),
                    "linkedin": li_meta["url"] if li_meta else "",
                    "linkedinMeta": payload.get("linkedinMeta") or {},
                    "role": payload.get("role") or "data-scientist",
                    "readiness": payload.get("readiness"),
                    "profile": {k: v for k, v in payload.items() if k not in {"snapshots", "events"}},
                    "tracking": payload.get("tracking", True),
                    "pollSeconds": payload.get("pollSeconds") or POLL_SECONDS,
                    "lastChecked": record.get("lastChecked"),
                    "nextCheckAt": record.get("nextCheckAt"),
                    "version": record.get("version", 0),
                }
            )
            self._data["students"][sid] = record
            self._save()
            return record

    def get(self, sid: str) -> dict | None:
        with self._lock:
            return self._data["students"].get(sid)

    def list(self) -> list[dict]:
        with self._lock:
            return list(self._data["students"].values())

    def delete(self, sid: str) -> bool:
        with self._lock:
            ok = self._data["students"].pop(sid, None) is not None
            self._save()
            return ok

    def due(self, now: datetime | None = None) -> list[str]:
        now = now or _now()
        due = []
        with self._lock:
            for sid, rec in self._data["students"].items():
                if not rec.get("tracking", True):
                    continue
                last = _parse_dt(rec.get("lastChecked"))
                interval = max(60, int(rec.get("pollSeconds") or POLL_SECONDS))
                if last is None or (now - last).total_seconds() >= interval:
                    due.append(sid)
        return due

    # -- refresh -----------------------------------------------------------
    def refresh(self, sid: str, *, force: bool = False, source: str = "monitor") -> dict | None:
        with self._lock:
            rec = self._data["students"].get(sid)
            if not rec:
                return None
            last = _parse_dt(rec.get("lastChecked"))
            if not force and last and (_now() - last).total_seconds() < MIN_FETCH_GAP:
                return rec  # cached; protects the GitHub quota
            github_handle = rec.get("github")
            linkedin_meta = parse_linkedin(rec.get("linkedin"))
            profile = dict(rec.get("profile") or {})
            profile["role"] = rec.get("role")
            profile["readiness"] = rec.get("readiness")
            linkedin_meta_extra = rec.get("linkedinMeta") or {}
            prev_snapshot = rec["snapshots"][-1] if rec.get("snapshots") else None
            prev_github = (prev_snapshot or {}).get("github") or {}

        github = fetch_github(github_handle) if github_handle else {
            "connected": False, "status": "missing", "handle": None, "score": 0,
            "metrics": {}, "skills": [], "activity": [], "languages": [], "recentRepos": [],
            "error": "No GitHub profile supplied.", "profileUrl": "",
        }
        # Persisted fallback: if GitHub is rate-limited and we have no in-process
        # cache, reuse the last connected snapshot stored on disk.
        if github.get("rateLimited") and not github.get("connected") and prev_github.get("connected"):
            github = copy.deepcopy(prev_github)
            github.update(
                {
                    "status": "cached",
                    "rateLimited": True,
                    "stale": True,
                    "error": None,
                    "message": (
                        "GitHub is rate-limiting this IP, so this is the last stored snapshot "
                        f"from {github.get('fetchedAt')}. Set GITHUB_TOKEN in backend/.env to refresh live."
                    ),
                }
            )
        linkedin = fetch_linkedin(linkedin_meta, linkedin_meta_extra)

        with self._lock:
            rec = self._data["students"].get(sid)
            if not rec:
                return None
            prev = rec["snapshots"][-1] if rec.get("snapshots") else None
            snapshot = build_snapshot(profile, github, linkedin, prev, source)
            rec["snapshots"].append(snapshot)
            rec["snapshots"] = rec["snapshots"][-MAX_SNAPSHOTS:]
            rec["latest"] = snapshot
            rec["checks"] = rec.get("checks", 0) + 1
            rec["lastChecked"] = snapshot["takenAt"]
            rec["nextCheckAt"] = _iso(_now() + timedelta(seconds=max(60, int(rec.get("pollSeconds") or POLL_SECONDS))))
            rec["version"] = rec.get("version", 0) + 1
            for event in snapshot["events"]:
                rec["events"].insert(0, {**event, "version": rec["version"]})
            rec["events"] = rec["events"][:MAX_EVENTS]
            self._save()
            return rec

    # -- views -------------------------------------------------------------
    def view(self, sid: str) -> dict | None:
        with self._lock:
            rec = self._data["students"].get(sid)
            if not rec:
                return None
            return _public_record(rec)

    def view_all(self) -> list[dict]:
        with self._lock:
            return [_public_record(r) for r in self._data["students"].values()]


def _public_record(rec: dict) -> dict:
    latest = rec.get("latest")
    history = [
        {
            "takenAt": s["takenAt"],
            "overall": s["progress"]["overall"],
            "commits30": (s.get("github") or {}).get("metrics", {}).get("commits30", 0),
            "repos": (s.get("github") or {}).get("metrics", {}).get("repos", 0),
            "stars": (s.get("github") or {}).get("metrics", {}).get("stars", 0),
            "skills": len(s.get("skills") or []),
        }
        for s in rec.get("snapshots", [])
    ]
    return {
        "id": rec["id"],
        "name": rec["name"],
        "github": rec.get("github"),
        "githubRepo": rec.get("githubRepo"),
        "linkedin": rec.get("linkedin"),
        "role": rec.get("role"),
        "createdAt": rec.get("createdAt"),
        "tracking": rec.get("tracking", True),
        "pollSeconds": rec.get("pollSeconds") or POLL_SECONDS,
        "checks": rec.get("checks", 0),
        "lastChecked": rec.get("lastChecked"),
        "nextCheckAt": rec.get("nextCheckAt"),
        "version": rec.get("version", 0),
        "latest": latest,
        "history": history,
        "events": rec.get("events", [])[:40],
    }


# ---------------------------------------------------------------------------
# background monitor
# ---------------------------------------------------------------------------


class ProgressMonitor:
    """A daemon thread that continuously re-checks every tracked student."""

    def __init__(self, store: ProgressStore, tick_seconds: int = 15):
        self.store = store
        self.tick_seconds = max(5, tick_seconds)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_tick: str | None = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="skillforge-progress-monitor", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def _run(self):
        # small delay so startup is fast
        self._stop.wait(2)
        while not self._stop.is_set():
            try:
                for sid in self.store.due():
                    if self._stop.is_set():
                        break
                    self.store.refresh(sid, source="monitor")
                self._last_tick = _iso(_now())
            except Exception:
                pass
            self._stop.wait(self.tick_seconds)

    @property
    def status(self) -> dict:
        return {
            "running": bool(self._thread and self._thread.is_alive()),
            "lastTick": self._last_tick,
            "pollSeconds": POLL_SECONDS,
            "tickSeconds": self.tick_seconds,
            "tracked": len(self.store.list()),
            "githubToken": bool(GITHUB_TOKEN),
        }


STORE = ProgressStore()
MONITOR = ProgressMonitor(STORE)
