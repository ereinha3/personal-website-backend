from fastapi import APIRouter, HTTPException
from app.services.github import github_service
from app.config import get_settings

router = APIRouter()


@router.get("/user")
async def get_user():
    """Get GitHub user profile."""
    settings = get_settings()
    try:
        user = await github_service.get_user(settings.github_username)
        return user
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/orgs")
async def get_orgs():
    """Get user's organizations."""
    settings = get_settings()
    try:
        orgs = await github_service.get_orgs(settings.github_username)
        return orgs
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/repos")
async def get_repos(sort: str = "updated", per_page: int = 100):
    """Get user repositories."""
    settings = get_settings()
    try:
        repos = await github_service.get_repos(
            settings.github_username, sort=sort, per_page=per_page
        )
        return repos
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/orgs/{org}/repos")
async def get_org_repos(org: str, per_page: int = 10):
    """Get organization repositories."""
    try:
        repos = await github_service.get_org_repos(org, per_page=per_page)
        return repos
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/activity")
async def get_activity(per_page: int = 30):
    """Get user activity (events)."""
    settings = get_settings()
    try:
        events = await github_service.get_user_events(
            settings.github_username, per_page=per_page
        )
        return events
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/commits")
async def get_commits(per_page: int = 10):
    """Get user commits (from push events)."""
    settings = get_settings()
    try:
        commits = await github_service.get_commits(
            settings.github_username, per_page=per_page
        )
        return commits
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/stats")
async def get_stats():
    """Get aggregated GitHub stats."""
    settings = get_settings()

    try:
        user = await github_service.get_user(settings.github_username)
        repos = await github_service.get_repos(settings.github_username, per_page=100)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")

    total_stars = sum(repo.get("stargazers_count", 0) for repo in repos)
    total_forks = sum(repo.get("forks_count", 0) for repo in repos)

    languages = {}
    for repo in repos:
        lang = repo.get("language")
        if lang:
            languages[lang] = languages.get(lang, 0) + 1

    top_languages = sorted(languages.items(), key=lambda x: x[1], reverse=True)[:10]

    return {
        "user": {
            "login": user.get("login"),
            "name": user.get("name"),
            "bio": user.get("bio"),
            "public_repos": user.get("public_repos"),
            "public_gists": user.get("public_gists"),
            "followers": user.get("followers"),
            "following": user.get("following"),
            "avatar_url": user.get("avatar_url"),
            "html_url": user.get("html_url"),
            "blog": user.get("blog"),
            "location": user.get("location"),
            "email": user.get("email"),
            "company": user.get("company"),
            "twitter_username": user.get("twitter_username"),
            "created_at": user.get("created_at"),
            "updated_at": user.get("updated_at"),
        },
        "repos": {
            "total": len(repos),
            "total_stars": total_stars,
            "total_forks": total_forks,
            "top_languages": [
                {"language": lang, "count": count} for lang, count in top_languages
            ],
        },
    }


@router.get("/rate-limit")
async def get_rate_limit():
    """Get GitHub API rate limit status."""
    try:
        rate_limit = await github_service.get_rate_limit()
        return rate_limit
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/contribution-timeline")
async def get_contribution_timeline(weeks: int = 52):
    """Get contribution timeline for skyline visualization."""
    settings = get_settings()
    try:
        timeline = await github_service.get_contribution_timeline(
            settings.github_username, weeks
        )
        return {"timeline": timeline}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/languages")
async def get_languages():
    """Get language distribution by % of code."""
    settings = get_settings()
    try:
        languages = await github_service.get_language_distribution(
            settings.github_username
        )
        return languages
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/dev-stats")
async def get_dev_stats():
    """Get comprehensive dev stats for portfolio."""
    settings = get_settings()
    try:
        stats = await github_service.get_dev_stats(settings.github_username)
        return stats
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/languages-debug")
async def get_languages_debug():
    """DEBUG: Get detailed language distribution with repo sources."""
    settings = get_settings()
    try:
        # Get all repos and calculate manually
        from app.services.github import GITHUB_API

        client = await github_service.get_client()

        all_repos = []

        # Get user's repos
        user_repos_response = await client.get(
            f"{GITHUB_API}/users/{settings.github_username}/repos",
            params={"per_page": 100, "type": "all"},
        )
        user_repos_response.raise_for_status()
        all_repos.extend(user_repos_response.json())

        # Get org repos from hardcoded list
        HARDCODED_ORGS = ["FarmGPU", "oregonquantgroup", "stateofthehart", "moneypharm"]
        for org in HARDCODED_ORGS:
            try:
                org_repos = await github_service.get_org_repos(org, per_page=100)
                all_repos.extend(org_repos)
            except Exception as e:
                print(f"Error fetching org {org}: {e}")

        # Calculate language distribution with repo details
        language_repos = {}
        seen = set()

        for repo in all_repos:
            full_name = repo.get("full_name")
            if full_name and full_name not in seen:
                seen.add(full_name)
                lang = repo.get("language")
                size = repo.get("size", 0)
                if lang and size > 0:
                    if lang not in language_repos:
                        language_repos[lang] = {"total_bytes": 0, "repos": []}
                    language_repos[lang]["total_bytes"] += size
                    language_repos[lang]["repos"].append(
                        {"name": full_name, "size": size}
                    )

        # Calculate percentages
        total_bytes = sum(
            lang_data["total_bytes"] for lang_data in language_repos.values()
        )
        result = {}
        for lang, data in language_repos.items():
            pct = (
                round((data["total_bytes"] / total_bytes) * 100, 2)
                if total_bytes > 0
                else 0
            )
            # Sort repos by size descending
            data["repos"].sort(key=lambda x: x["size"], reverse=True)
            result[lang] = {
                "percentage": pct,
                "total_bytes": data["total_bytes"],
                "repo_count": len(data["repos"]),
                "top_repos": data["repos"][:10],  # Top 10 repos
            }

        # Sort by percentage
        sorted_result = dict(
            sorted(result.items(), key=lambda x: x[1]["percentage"], reverse=True)
        )

        return {
            "total_bytes": total_bytes,
            "total_repos": len(seen),
            "languages": sorted_result,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/top-repos")
async def get_top_repos(limit: int = 5):
    """Get repos with most commits by user."""
    settings = get_settings()
    try:
        repos = await github_service.get_top_repos_by_commits(
            settings.github_username, limit
        )
        return repos
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")


@router.get("/contributions")
async def get_contributions():
    """Get contribution calendar data."""
    settings = get_settings()
    try:
        contributions = await github_service.get_contribution_calendar(
            settings.github_username
        )
        return contributions
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")
