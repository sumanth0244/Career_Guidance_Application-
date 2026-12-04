"""GitHub Research Agent - analyzes GitHub profile and repositories."""
import base64
import httpx
import structlog
from typing import Dict, Any, Optional, List
from datetime import datetime
from collections import Counter

from agents.base import BaseAgent
from schemas.agent import AgentType, GitHubExtractionResult
from core.config import settings

logger = structlog.get_logger(__name__)


class GitHubResearchAgent(BaseAgent):
    """Agent for analyzing GitHub profile and repositories."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.GITHUB_RESEARCH, config)
        self.github_token = (config or {}).get("github_token") or settings.GITHUB_TOKEN
        self.client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self.client is None:
            headers = {
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": "Student-Intelligence-Agent/1.0"
            }
            if self.github_token:
                headers["Authorization"] = f"Bearer {self.github_token}"
            self.client = httpx.AsyncClient(headers=headers, timeout=30.0)
        return self.client

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and analyze GitHub profile information."""
        self.update_progress(10, "Initializing GitHub analysis")

        github_username = input_data.get("github_username")
        github_url = input_data.get("github_url")

        if not github_username and not github_url:
            raise ValueError("Either github_username or github_url must be provided")

        # Extract username from URL if needed
        if github_url and not github_username:
            github_username = github_url.rstrip("/").split("/")[-1]

        self.update_progress(20, f"Fetching data for user: {github_username}")

        try:
            client = await self._get_client()

            # Fetch user profile
            user_data = await self._fetch_user(client, github_username)
            if not user_data:
                raise ValueError(f"GitHub user '{github_username}' not found")

            # Fetch repositories
            repos = await self._fetch_repositories(client, github_username)

            # Analyze repositories
            self.update_progress(50, "Analyzing repositories")
            analysis = self._analyze_repositories(repos)

            # Enrich top non-fork repositories with README descriptions and evidence-backed technologies
            self.update_progress(65, "Fetching repository READMEs")
            await self._enrich_with_readmes(client, github_username, analysis["repositories"], analysis["technologies"])

            # Fetch commit activity (limited for public repos)
            commit_activity = await self._fetch_commit_activity(client, github_username, repos[:10])

            self.update_progress(80, "Structuring results")

            result = GitHubExtractionResult(
                username=user_data.get("login"),
                public_repos=user_data.get("public_repos", 0),
                repositories=analysis["repositories"],
                languages=analysis["languages"],
                technologies=analysis["technologies"],
                commit_activity=commit_activity,
                open_source_contributions=analysis["contributions"],
                extraction_confidence={
                    "username": 1.0,
                    "public_repos": 1.0,
                    "repositories": 0.9,
                    "languages": 0.85,
                    "technologies": 0.8,
                    "commit_activity": 0.7,
                }
            )

            return result.model_dump()

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValueError(f"GitHub user '{github_username}' not found")
            elif e.response.status_code == 403:
                raise ValueError("GitHub API rate limit exceeded. Provide a GitHub token for higher limits.")
            raise
        except Exception as e:
            logger.error("GitHub extraction failed", error=str(e))
            raise

    async def _fetch_user(self, client: httpx.AsyncClient, username: str) -> Optional[Dict]:
        """Fetch GitHub user profile."""
        response = await client.get(f"https://api.github.com/users/{username}")
        if response.status_code == 200:
            return response.json()
        return None

    async def _fetch_repositories(self, client: httpx.AsyncClient, username: str) -> List[Dict]:
        """Fetch user's public repositories."""
        repos = []
        page = 1
        per_page = 100

        while True:
            response = await client.get(
                f"https://api.github.com/users/{username}/repos",
                params={"page": page, "per_page": per_page, "sort": "updated", "direction": "desc"}
            )
            if response.status_code != 200:
                break

            page_repos = response.json()
            if not page_repos:
                break

            repos.extend(page_repos)
            if len(page_repos) < per_page:
                break
            page += 1
            if page > 10:  # Limit to 1000 repos max
                break

        return repos

    async def _fetch_commit_activity(
        self, client: httpx.AsyncClient, username: str, repos: List[Dict]
    ) -> Dict[str, Any]:
        """Fetch commit activity for top repositories."""
        activity = {
            "total_commits": 0,
            "repos_analyzed": 0,
            "recent_activity": [],
            "languages_by_commits": {}
        }

        for repo in repos[:5]:  # Analyze top 5 repos
            try:
                repo_name = repo.get("name")
                if not repo_name:
                    continue

                # Get commit activity stats
                stats_response = await client.get(
                    f"https://api.github.com/repos/{username}/{repo_name}/stats/contributors"
                )
                if stats_response.status_code == 200:
                    stats = stats_response.json()
                    for contributor in stats:
                        if contributor.get("author", {}).get("login") == username:
                            weeks = contributor.get("weeks", [])
                            total = sum(w.get("c", 0) for w in weeks)
                            activity["total_commits"] += total
                            activity["repos_analyzed"] += 1

                            # Recent activity (last 4 weeks)
                            recent = sum(w.get("c", 0) for w in weeks[-4:])
                            if recent > 0:
                                activity["recent_activity"].append({
                                    "repo": repo_name,
                                    "recent_commits": recent
                                })
                            break

            except Exception:
                continue  # Skip repos we can't access

        return activity

    def _analyze_repositories(self, repos: List[Dict]) -> Dict[str, Any]:
        """Analyze repositories to extract technologies and project details."""
        languages = Counter()
        technologies = set()
        repositories = []
        contributions = []

        for repo in repos:
            # Skip forks unless they have significant commits
            if repo.get("fork") and repo.get("forks_count", 0) == 0:
                continue

            repo_info = {
                "name": repo.get("name"),
                "description": repo.get("description"),
                "url": repo.get("html_url"),
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "language": repo.get("language"),
                "topics": repo.get("topics", []),
                "created_at": repo.get("created_at"),
                "updated_at": repo.get("pushed_at"),
                "size_kb": repo.get("size", 0),
                "is_fork": repo.get("fork", False),
                "license": repo.get("license", {}).get("name") if repo.get("license") else None,
            }

            # Track languages
            if repo.get("language"):
                languages[repo["language"]] += 1

            # Extract technologies from topics and description
            techs = self._extract_technologies(repo)
            technologies.update(techs)
            repo_info["technologies"] = list(techs)

            repositories.append(repo_info)

            # Check for open source contributions (PRs to other repos)
            if not repo.get("fork"):
                contributions.append({
                    "repo": repo.get("name"),
                    "type": "original_project",
                    "description": repo.get("description"),
                    "stars": repo.get("stargazers_count", 0)
                })

        # Sort repositories by stars/activity
        repositories.sort(key=lambda x: (x["stars"], x["updated_at"] or ""), reverse=True)

        return {
            "repositories": repositories[:50],  # Top 50
            "languages": dict(languages.most_common(20)),
            "technologies": list(technologies)[:30],
            "contributions": contributions[:20]
        }

    def _extract_technologies(self, repo: Dict) -> set:
        """Extract technologies from repository metadata."""
        techs = set()

        # From topics
        for topic in repo.get("topics", []):
            techs.add(topic.lower().replace("-", " "))

        # From language
        if repo.get("language"):
            techs.add(repo["language"].lower())

        # From description keywords
        desc = (repo.get("description") or "").lower()
        tech_keywords = [
            "react", "vue", "angular", "svelte", "next.js", "nuxt",
            "django", "flask", "fastapi", "express", "spring", "rails",
            "tensorflow", "pytorch", "keras", "scikit-learn", "pandas",
            "docker", "kubernetes", "aws", "gcp", "azure", "terraform",
            "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
            "git", "github actions", "jenkins", "ci/cd",
            "typescript", "javascript", "python", "java", "go", "rust", "c++",
            "graphql", "rest", "grpc", "microservices",
        ]
        for kw in tech_keywords:
            if kw in desc:
                techs.add(kw)

        return techs

    async def _enrich_with_readmes(
        self,
        client: httpx.AsyncClient,
        username: str,
        repositories: List[Dict[str, Any]],
        all_technologies: List[str],
    ) -> None:
        """Fetch README.md for top non-fork repositories to extract project summaries and tool evidence."""
        enriched = 0
        tech_set = set(all_technologies)
        for repo in repositories:
            if enriched >= 8:
                break
            if repo.get("is_fork"):
                continue
            repo_name = repo.get("name")
            if not repo_name:
                continue
            try:
                resp = await client.get(f"https://api.github.com/repos/{username}/{repo_name}/readme")
                if resp.status_code != 200:
                    continue
                payload = resp.json()
                encoded = payload.get("content", "")
                if not encoded:
                    continue
                readme_text = base64.b64decode(encoded).decode("utf-8", errors="ignore")
                # Extract first meaningful non-heading paragraph as summary
                paragraphs = [
                    p.strip()
                    for p in readme_text.split("\n\n")
                    if p.strip() and not p.strip().startswith("#") and not p.strip().startswith("![")
                ]
                if paragraphs:
                    summary = " ".join(paragraphs[0].splitlines())[:300]
                    repo["readme_summary"] = summary
                    if not repo.get("description"):
                        repo["description"] = summary
                readme_techs = self._extract_technologies({"description": readme_text[:3000], "topics": []})
                if readme_techs:
                    merged_techs = list(dict.fromkeys(repo.get("technologies", []) + list(readme_techs)))
                    repo["technologies"] = merged_techs
                    tech_set.update(readme_techs)
                enriched += 1
            except Exception:
                continue
        all_technologies[:] = list(tech_set)[:30]

    async def close(self):
        """Close HTTP client."""
        if self.client:
            await self.client.aclose()
            self.client = None