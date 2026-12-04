"""Developer Intelligence integrations for GitHub and LinkedIn.

GitHub data is fetched from the official REST API. LinkedIn uses the
member-authorized OpenID Connect flow and only returns fields permitted by
that LinkedIn application. No scraping is performed.
"""
from __future__ import annotations

import copy
import os
import secrets
import time
from pathlib import Path
from collections import Counter
from typing import Any
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

router = APIRouter(prefix="/api/developer", tags=["Developer Intelligence"])

GITHUB_API = "https://api.github.com"
LINKEDIN_AUTH = "https://www.linkedin.com/oauth/v2/authorization"
LINKEDIN_TOKEN = "https://www.linkedin.com/oauth/v2/accessToken"
LINKEDIN_USERINFO = "https://api.linkedin.com/v2/userinfo"
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# Demo/local-development session storage. Use a shared persistent session store
# and encrypted token storage before deploying multiple workers or production.
_linkedin_sessions: dict[str, dict[str, Any]] = {}
_oauth_states: dict[str, tuple[str, float]] = {}
# Last successful GitHub payload per username, so a quota-exhausted demo can
# still render the last known analysis instead of a hard error.
_github_cache: dict[str, dict[str, Any]] = {}


class AnalyzeRequest(BaseModel):
    github_username: str = Field(min_length=1, max_length=39, pattern=r"^[A-Za-z0-9-]+$")


def _session_id(request: Request) -> str | None:
    return request.cookies.get("skillforge_session")


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "SkillForge-AI-Developer-Agent",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def _github_get(client: httpx.AsyncClient, path: str, params: dict | None = None):
    response = await client.get(f"{GITHUB_API}{path}", params=params, headers=_github_headers())
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="GitHub user or resource not found.")
    if response.status_code == 403:
        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining == "0" or "rate limit" in response.text.lower():
            reset = response.headers.get("X-RateLimit-Reset")
            when = ""
            if reset:
                try:
                    when = time.strftime(" It resets around %H:%M UTC.", time.gmtime(int(reset)))
                except (TypeError, ValueError):
                    when = ""
            raise HTTPException(
                status_code=429,
                detail=(
                    "GitHub's anonymous API quota (60 requests/hour/IP) is exhausted." + when +
                    " Set GITHUB_TOKEN in backend/.env to raise the limit to 5,000 requests/hour, then retry."
                ),
            )
    if response.status_code >= 400:
        raise HTTPException(status_code=response.status_code, detail=f"GitHub API error: {response.text[:250]}")
    return response.json()


def _level_from_activity(pushes: int, prs: int, repos: int) -> str:
    score = pushes * 2 + prs * 3 + repos
    if score >= 80:
        return "high"
    if score >= 20:
        return "moderate"
    return "early / limited public signal"


def build_developer_insights(github: dict, linkedin: dict | None) -> dict:
    repos = github["repositories"]
    events = github["events"]
    language_counts = Counter(r["language"] for r in repos if r.get("language"))
    topic_counts = Counter(topic for r in repos for topic in r.get("topics", []))
    event_counts = Counter(e.get("type", "Other") for e in events)
    pushes = sum(1 for e in events if e.get("type") == "PushEvent")
    prs = sum(1 for e in events if e.get("type") == "PullRequestEvent")
    issues = sum(1 for e in events if e.get("type") == "IssuesEvent")
    commits = sum(len((e.get("payload") or {}).get("commits") or []) for e in events if e.get("type") == "PushEvent")

    skills = []
    for language, count in language_counts.most_common(8):
        skills.append({"name": language, "evidence": f"Primary language in {count} public repositories", "confidence": "repository metadata"})
    for topic, count in topic_counts.most_common(8):
        if topic.lower() not in {s["name"].lower() for s in skills}:
            skills.append({"name": topic, "evidence": f"Repository topic in {count} public repositories", "confidence": "repository metadata"})

    strengths = []
    if len(repos) >= 5:
        strengths.append("Maintains a visible portfolio of multiple public repositories.")
    if pushes >= 5:
        strengths.append("Recent public push events indicate ongoing repository activity.")
    if prs:
        strengths.append("Public pull-request activity suggests experience with collaborative workflows.")
    if issues:
        strengths.append("Public issue activity suggests participation in project maintenance or discussion.")
    if not strengths:
        strengths.append("The public GitHub footprint is currently limited; add representative projects to improve the evidence available to this analysis.")

    recommendations = []
    if len(repos) < 3:
        recommendations.append("Publish 2–3 focused projects with clear READMEs, setup instructions and screenshots.")
    if not prs:
        recommendations.append("Contribute a small pull request to an established open-source project and document the change.")
    if not language_counts:
        recommendations.append("Add source-code repositories with language metadata so the agent can identify technology signals.")
    if not recommendations:
        recommendations.append("Keep project READMEs, contribution notes and pinned repositories up to date to make your portfolio easier to evaluate.")

    profile = github["profile"]
    linkedin_summary = None
    if linkedin:
        linkedin_summary = {
            "name": linkedin.get("name"),
            "email": linkedin.get("email"),
            "picture": linkedin.get("picture"),
            "source": "LinkedIn OpenID Connect (member-authorized)",
        }

    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "developer": {
            "name": profile.get("name") or profile.get("login"),
            "username": profile.get("login"),
            "avatar_url": profile.get("avatar_url"),
            "bio": profile.get("bio"),
            "location": profile.get("location"),
            "company": profile.get("company"),
            "profile_url": profile.get("html_url"),
            "followers": profile.get("followers", 0),
            "following": profile.get("following", 0),
            "public_repositories": profile.get("public_repos", 0),
            "created_at": profile.get("created_at"),
        },
        "linkedin": linkedin_summary,
        "metrics": {
            "repositories_analyzed": len(repos),
            "public_events_sampled": len(events),
            "push_events": pushes,
            "commit_count_in_sampled_pushes": commits,
            "pull_request_events": prs,
            "issue_events": issues,
            "activity_level": _level_from_activity(pushes, prs, len(repos)),
        },
        "languages": [{"name": name, "repositories": count} for name, count in language_counts.most_common()],
        "skills_detected": skills,
        "recent_repositories": repos[:8],
        "event_breakdown": [{"type": name, "count": count} for name, count in event_counts.most_common()],
        "strengths": strengths,
        "recommendations": recommendations,
        "limitations": [
            "GitHub activity is based on the public events feed, which is a limited recent sample, not a complete lifetime contribution history.",
            "Languages and topics are repository-level signals; they do not prove an individual's proficiency.",
            "LinkedIn fields are limited to the permissions granted to this app. Additional member or job data requires separate LinkedIn product access and approval.",
        ],
    }


@router.get("/status")
async def developer_status(request: Request):
    sid = _session_id(request)
    li = _linkedin_sessions.get(sid or "")
    return {
        "github_token_configured": bool(os.getenv("GITHUB_TOKEN", "").strip()),
        "linkedin_configured": bool(os.getenv("LINKEDIN_CLIENT_ID") and os.getenv("LINKEDIN_CLIENT_SECRET") and os.getenv("LINKEDIN_REDIRECT_URI")),
        "linkedin_connected": bool(li),
        "linkedin_profile": li.get("profile") if li else None,
    }


@router.get("/linkedin/connect")
async def linkedin_connect(request: Request):
    client_id = os.getenv("LINKEDIN_CLIENT_ID", "").strip()
    redirect_uri = os.getenv("LINKEDIN_REDIRECT_URI", "").strip()
    if not client_id or not redirect_uri:
        raise HTTPException(status_code=503, detail="Configure LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET and LINKEDIN_REDIRECT_URI in backend/.env first.")
    sid = _session_id(request) or secrets.token_urlsafe(24)
    state = secrets.token_urlsafe(32)
    _oauth_states[state] = (sid, time.time() + 600)
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "state": state,
        "scope": "openid profile email",
    }
    response = RedirectResponse(f"{LINKEDIN_AUTH}?{urlencode(params)}")
    response.set_cookie("skillforge_session", sid, httponly=True, samesite="lax", secure=os.getenv("COOKIE_SECURE", "false").lower() == "true", max_age=60 * 60 * 24 * 7)
    return response


@router.get("/linkedin/callback")
async def linkedin_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    if error:
        return RedirectResponse(f"{FRONTEND_URL}/?linkedin_error={urlencode({'error': error})[6:]}")
    stored = _oauth_states.pop(state or "", None)
    if not code or not stored or stored[1] < time.time():
        raise HTTPException(status_code=400, detail="LinkedIn authorization state is missing, invalid or expired. Please connect again.")
    sid = stored[0]
    client_id = os.getenv("LINKEDIN_CLIENT_ID", "").strip()
    client_secret = os.getenv("LINKEDIN_CLIENT_SECRET", "").strip()
    redirect_uri = os.getenv("LINKEDIN_REDIRECT_URI", "").strip()
    if not client_id or not client_secret or not redirect_uri:
        raise HTTPException(status_code=503, detail="LinkedIn OAuth credentials are not configured.")
    async with httpx.AsyncClient(timeout=20) as client:
        token_response = await client.post(LINKEDIN_TOKEN, data={
            "grant_type": "authorization_code", "code": code,
            "client_id": client_id, "client_secret": client_secret,
            "redirect_uri": redirect_uri,
        }, headers={"Content-Type": "application/x-www-form-urlencoded"})
        if token_response.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"LinkedIn token exchange failed: {token_response.text[:250]}")
        access_token = token_response.json().get("access_token")
        user_response = await client.get(LINKEDIN_USERINFO, headers={"Authorization": f"Bearer {access_token}"})
        if user_response.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"LinkedIn profile request failed: {user_response.text[:250]}")
        userinfo = user_response.json()
    _linkedin_sessions[sid] = {"profile": userinfo, "access_token": access_token, "connected_at": time.time()}
    response = RedirectResponse(f"{FRONTEND_URL}/?linkedin=connected")
    response.set_cookie("skillforge_session", sid, httponly=True, samesite="lax", secure=os.getenv("COOKIE_SECURE", "false").lower() == "true", max_age=60 * 60 * 24 * 7)
    return response


@router.post("/linkedin/disconnect")
async def linkedin_disconnect(request: Request):
    sid = _session_id(request)
    if sid:
        _linkedin_sessions.pop(sid, None)
    return {"ok": True, "linkedin_connected": False}


@router.post("/analyze")
async def analyze_developer(body: AnalyzeRequest, request: Request):
    username = body.github_username.strip()
    sid = _session_id(request)
    linkedin = (_linkedin_sessions.get(sid or "") or {}).get("profile")
    cached = _github_cache.get(username.lower())
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            profile = await _github_get(client, f"/users/{username}")
            repositories = await _github_get(client, f"/users/{username}/repos", {"sort": "updated", "per_page": 100, "type": "owner"})
            events = await _github_get(client, f"/users/{username}/events/public", {"per_page": 100})
    except HTTPException as exc:
        if exc.status_code == 429 and cached:
            result = build_developer_insights(cached, linkedin)
            result["rate_limited"] = True
            result["stale"] = True
            result["notice"] = (
                "GitHub is rate-limiting this IP, so this is the last cached analysis. " + str(exc.detail)
            )
            return result
        raise

    repo_items = []
    for repo in repositories:
        repo_items.append({
            "name": repo.get("name"),
            "description": repo.get("description"),
            "url": repo.get("html_url"),
            "language": repo.get("language"),
            "stars": repo.get("stargazers_count", 0),
            "forks": repo.get("forks_count", 0),
            "updated_at": repo.get("updated_at"),
            "pushed_at": repo.get("pushed_at"),
            "topics": repo.get("topics", []),
            "is_fork": repo.get("fork", False),
        })
    event_items = [{
        "type": e.get("type"),
        "created_at": e.get("created_at"),
        "repo": (e.get("repo") or {}).get("name"),
        "payload": e.get("payload") or {},
    } for e in events]
    github_data = {"profile": profile, "repositories": repo_items, "events": event_items}
    _github_cache[username.lower()] = copy.deepcopy(github_data)
    return build_developer_insights(github_data, linkedin)
