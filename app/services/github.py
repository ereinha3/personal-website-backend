import httpx
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Any
from app.config import get_settings

GITHUB_API = "https://api.github.com"


class CacheEntry:
    def __init__(self, data: Any, expires_at: datetime):
        self.data = data
        self.expires_at = expires_at


class GitHubCache:
    def __init__(self):
        self._cache: dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Any]:
        async with self._lock:
            entry = self._cache.get(key)
            if entry and datetime.now() < entry.expires_at:
                return entry.data
            return None

    async def set(self, key: str, data: Any, ttl_minutes: int):
        async with self._lock:
            expires_at = datetime.now() + timedelta(minutes=ttl_minutes)
            self._cache[key] = CacheEntry(data, expires_at)

    async def clear(self):
        async with self._lock:
            self._cache.clear()


class GitHubService:
    def __init__(self):
        self.settings = get_settings()
        self.cache = GitHubCache()
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def headers(self) -> dict:
        headers = {"Accept": "application/vnd.github.v3+json"}
        headers.update(self.settings.github_headers)
        return headers

    async def get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(headers=self.headers, timeout=30.0)
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_user(self, username: str) -> dict:
        cache_key = f"user:{username}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        response = await client.get(f"{GITHUB_API}/users/{username}")
        response.raise_for_status()
        data = response.json()

        await self.cache.set(cache_key, data, self.settings.cache_duration_minutes)
        return data

    async def get_orgs(self, username: str) -> list:
        """Get organizations the user is a member of."""
        cache_key = f"orgs:{username}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        response = await client.get(f"{GITHUB_API}/users/{username}/orgs")
        response.raise_for_status()
        data = response.json()

        await self.cache.set(cache_key, data, 60)  # Cache orgs for 1 hour
        return data

    async def get_repos(
        self, username: str, sort: str = "updated", per_page: int = 100
    ) -> list:
        cache_key = f"repos:{username}:{sort}:{per_page}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        response = await client.get(
            f"{GITHUB_API}/users/{username}/repos",
            params={"sort": sort, "per_page": per_page},
        )
        response.raise_for_status()
        data = response.json()

        await self.cache.set(cache_key, data, self.settings.cache_duration_minutes)
        return data

    async def get_org_repos(
        self, org: str, sort: str = "updated", per_page: int = 50
    ) -> list:
        cache_key = f"org_repos:{org}:{sort}:{per_page}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        response = await client.get(
            f"{GITHUB_API}/orgs/{org}/repos",
            params={"sort": sort, "per_page": per_page, "type": "all"},
        )
        response.raise_for_status()
        data = response.json()

        filtered_repos = []
        username = self.settings.github_username

        for repo in data:
            repo_name = repo.get("full_name", "")
            if repo_name.startswith(f"{username}/"):
                filtered_repos.append(repo)
            else:
                try:
                    commits_response = await client.get(
                        f"{GITHUB_API}/repos/{org}/{repo.get('name')}/commits",
                        params={"author": username, "per_page": 1},
                    )
                    if commits_response.status_code == 200:
                        commits_data = commits_response.json()
                        if commits_data:
                            filtered_repos.append(repo)
                except Exception:
                    pass

        await self.cache.set(
            cache_key, filtered_repos, self.settings.cache_duration_minutes
        )
        return filtered_repos

    async def get_user_events(self, username: str, per_page: int = 30) -> list:
        cache_key = f"events:{username}:{per_page}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        response = await client.get(
            f"{GITHUB_API}/users/{username}/events", params={"per_page": per_page}
        )
        response.raise_for_status()
        data = response.json()

        await self.cache.set(cache_key, data, self.settings.cache_duration_minutes)
        return data

    async def get_commits(self, username: str, per_page: int = 10) -> list:
        cache_key = f"commits:{username}:{per_page}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()

        all_commits = []
        repos_response = await client.get(
            f"{GITHUB_API}/users/{username}/repos",
            params={"per_page": 100, "sort": "updated"},
        )
        repos_response.raise_for_status()
        repos = repos_response.json()

        for repo in repos[:20]:
            try:
                commits_response = await client.get(
                    f"{GITHUB_API}/repos/{username}/{repo['name']}/commits",
                    params={"per_page": 5, "author": username},
                )
                if commits_response.status_code == 200:
                    commits = commits_response.json()
                    for commit in commits:
                        all_commits.append(
                            {
                                "repo": f"{username}/{repo['name']}",
                                "message": commit.get("commit", {})
                                .get("message", "")
                                .split("\n")[0],
                                "sha": commit.get("sha", "")[:7],
                                "url": commit.get("html_url", ""),
                                "date": commit.get("commit", {})
                                .get("author", {})
                                .get("date", ""),
                            }
                        )
            except Exception:
                continue

        all_commits.sort(key=lambda x: x["date"], reverse=True)
        commits = all_commits[:per_page]

        await self.cache.set(cache_key, commits, self.settings.cache_duration_minutes)
        return commits

    async def get_rate_limit(self) -> dict:
        client = await self.get_client()
        response = await client.get(f"{GITHUB_API}/rate_limit")
        response.raise_for_status()
        return response.json()

    async def get_contribution_timeline(self, username: str, weeks: int = 52) -> list:
        """Get commit counts per week for skyline visualization. Includes ALL commits from all repos user has access to."""
        cache_key = f"contributions:{username}:{weeks}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()

        all_commits_by_week = {}

        # Get ALL user repos (public + private with full token)
        repos_response = await client.get(
            f"{GITHUB_API}/users/{username}/repos",
            params={"per_page": 100, "type": "all", "sort": "updated"},
        )
        repos_response.raise_for_status()
        repos = repos_response.json()

        # Also get org repos where user is a member
        try:
            orgs_response = await client.get(f"{GITHUB_API}/users/{username}/orgs")
            if orgs_response.status_code == 200:
                orgs = orgs_response.json()
                for org in orgs:
                    try:
                        org_repos_response = await client.get(
                            f"{GITHUB_API}/orgs/{org['login']}/repos",
                            params={"per_page": 100, "type": "all"},
                        )
                        if org_repos_response.status_code == 200:
                            org_repos = org_repos_response.json()
                            repos.extend(org_repos)
                    except:
                        continue
        except:
            pass

        # Dedupe repos
        repo_names = set()
        unique_repos = []
        for repo in repos:
            if repo["full_name"] not in repo_names:
                repo_names.add(repo["full_name"])
                unique_repos.append(repo)

        # Fetch commits from each repo
        for repo in unique_repos[:50]:
            try:
                commits_response = await client.get(
                    f"{GITHUB_API}/repos/{repo['full_name']}/commits",
                    params={"per_page": 100, "author": username},
                )
                if commits_response.status_code == 200:
                    commits = commits_response.json()
                    for commit in commits:
                        date = (
                            commit.get("commit", {}).get("author", {}).get("date", "")
                        )
                        if date:
                            # Get week number (ISO week)
                            from datetime import datetime

                            try:
                                dt = datetime.fromisoformat(date.replace("Z", "+00:00"))
                                # Calculate week key (year-week)
                                week_key = (
                                    f"{dt.isocalendar()[0]}-W{dt.isocalendar()[1]:02d}"
                                )
                                all_commits_by_week[week_key] = (
                                    all_commits_by_week.get(week_key, 0) + 1
                                )
                            except:
                                continue
            except:
                continue

        # Convert to sorted list
        timeline = [
            {"week": week, "count": count}
            for week, count in sorted(all_commits_by_week.items())
        ][-weeks:]

        await self.cache.set(cache_key, timeline, self.settings.cache_duration_minutes)
        return timeline

    async def get_language_distribution(self, username: str) -> dict:
        """Get language distribution based on actual code bytes across user's repos and org repos."""
        cache_key = f"languages:{username}"
        # TEMPORARILY DISABLED CACHE FOR DEBUGGING
        # cached = await self.cache.get(cache_key)
        # if cached:
        #     return cached

        client = await self.get_client()

        all_repos = []

        # Get user's repos (both public and private with full token)
        user_repos_response = await client.get(
            f"{GITHUB_API}/users/{username}/repos",
            params={"per_page": 100, "type": "all"},
        )
        user_repos_response.raise_for_status()
        all_repos.extend(user_repos_response.json())

        # Check for more pages
        while "next" in user_repos_response.links:
            user_repos_response = await client.get(
                user_repos_response.links["next"]["url"]
            )
            all_repos.extend(user_repos_response.json())

        # Also get org repos where user is a member
        try:
            orgs_response = await client.get(f"{GITHUB_API}/users/{username}/orgs")
            if orgs_response.status_code == 200:
                orgs = orgs_response.json()
                for org in orgs:
                    try:
                        org_repos_response = await client.get(
                            f"{GITHUB_API}/orgs/{org['login']}/repos",
                            params={"per_page": 100, "type": "all"},
                        )
                        if org_repos_response.status_code == 200:
                            org_repos = org_repos_response.json()
                            all_repos.extend(org_repos)
                    except:
                        continue
        except:
            pass

        # Deduplicate repos by full_name
        seen = set()
        unique_repos = []
        for repo in all_repos:
            full_name = repo.get("full_name")
            if full_name and full_name not in seen:
                seen.add(full_name)
                unique_repos.append(repo)

        language_bytes: dict = {}

        # DEBUG: Log all repos and their languages
        import logging

        logger = logging.getLogger(__name__)
        logger.warning(f"DEBUG: Processing {len(unique_repos)} unique repos")
        for repo in unique_repos:
            lang = repo.get("language")
            size = repo.get("size", 0)
            full_name = repo.get("full_name", "unknown")
            if lang:
                logger.warning(f"DEBUG: {full_name}: {lang} - {size} bytes")
            # Exclude ASP.NET - Unity assets and random source code
            if lang and size > 0 and lang != "ASP.NET":
                language_bytes[lang] = language_bytes.get(lang, 0) + size

        total_bytes = sum(language_bytes.values())
        if total_bytes > 0:
            language_percentages = {
                lang: round((bytes_count / total_bytes) * 100, 2)
                for lang, bytes_count in language_bytes.items()
            }
        else:
            language_percentages = {}

        sorted_languages = dict(
            sorted(language_percentages.items(), key=lambda x: x[1], reverse=True)
        )

        await self.cache.set(
            cache_key, sorted_languages, self.settings.cache_duration_minutes
        )
        return sorted_languages

    async def get_top_repos_by_commits(self, username: str, limit: int = 5) -> list:
        """Get repos with most commits by user."""
        cache_key = f"top_repos:{username}:{limit}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        events_response = await client.get(
            f"{GITHUB_API}/users/{username}/events",
            params={"per_page": 100},
        )
        events_response.raise_for_status()
        events = events_response.json()

        repo_commits = {}
        for event in events:
            if event.get("type") == "PushEvent":
                repo_name = event.get("repo", {}).get("name", "")
                repo_commits[repo_name] = repo_commits.get(repo_name, 0) + 1

        sorted_repos = sorted(repo_commits.items(), key=lambda x: x[1], reverse=True)[
            :limit
        ]
        top_repos = [{"repo": repo, "commits": count} for repo, count in sorted_repos]

        await self.cache.set(cache_key, top_repos, self.settings.cache_duration_minutes)
        return top_repos

    async def get_contribution_calendar(self, username: str) -> dict:
        cache_key = f"contributions:{username}"
        cached = await self.cache.get(cache_key)
        if cached:
            return cached

        client = await self.get_client()
        response = await client.get(
            f"{GITHUB_API}/users/{username}/events", params={"per_page": 100}
        )
        response.raise_for_status()
        events = response.json()

        contributions = {}
        for event in events:
            if event.get("type") == "PushEvent":
                date = event.get("created_at", "")[:10]
                contributions[date] = contributions.get(date, 0) + len(
                    event.get("payload", {}).get("commits", [])
                )

        await self.cache.set(
            cache_key, contributions, self.settings.cache_duration_minutes
        )
        return contributions

    async def get_dev_stats(self, username: str) -> dict:
        client = await self.get_client()
        all_repos = []

        user_response = await client.get(
            f"{GITHUB_API}/users/{username}/repos",
            params={"type": "all", "sort": "updated", "per_page": 100},
        )
        if user_response.status_code == 200:
            all_repos.extend(user_response.json())

        orgs_response = await client.get(f"{GITHUB_API}/user/orgs")
        if orgs_response.status_code == 200:
            orgs = orgs_response.json()
            for org in orgs:
                org_login = org.get("login")
                if org_login:
                    org_repos_response = await client.get(
                        f"{GITHUB_API}/orgs/{org_login}/repos",
                        params={"type": "all", "per_page": 100},
                    )
                    if org_repos_response.status_code == 200:
                        all_repos.extend(org_repos_response.json())

        seen = set()
        unique_repos = []
        for r in all_repos:
            if r["full_name"] not in seen:
                seen.add(r["full_name"])
                unique_repos.append(r)

        owned_repos = [
            r for r in unique_repos if r.get("owner", {}).get("login") == username
        ]

        total_repos = len(unique_repos)
        total_stars = sum(r.get("stargazers_count", 0) for r in unique_repos)

        languages = await self.get_language_distribution(username)

        total_bytes = sum(r.get("size", 0) for r in unique_repos)
        total_lines = int(total_bytes * 1024 / 30) if total_bytes > 0 else 0

        contribution_timeline = await self.get_contribution_timeline(username)

        return {
            "total_repos": total_repos,
            "total_stars": total_stars,
            "total_lines": total_lines,
            "languages": languages,
            "contribution_timeline": contribution_timeline,
            "owned_repos": [
                {
                    "name": r["name"],
                    "full_name": r["full_name"],
                    "stars": r.get("stargazers_count", 0),
                    "language": r.get("language"),
                    "description": r.get("description"),
                    "html_url": r.get("html_url"),
                }
                for r in sorted(
                    owned_repos,
                    key=lambda x: x.get("stargazers_count", 0),
                    reverse=True,
                )[:10]
            ],
        }


github_service = GitHubService()
