from fastapi import APIRouter, HTTPException
from pathlib import Path
import re
import yaml
from typing import Optional
from app.config import get_settings

router = APIRouter()

KNOWLEDGE_DIR = Path(__file__).parent.parent.parent / "knowledge"
PROJECTS_DIR = KNOWLEDGE_DIR / "projects"


def parse_markdown_frontmatter(content: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from markdown content."""
    frontmatter_pattern = r"^---\s*\n(.*?)\n---\s*\n"
    match = re.match(frontmatter_pattern, content, re.DOTALL)

    if match:
        frontmatter_yaml = match.group(1)
        body = content[match.end() :]
        try:
            metadata = yaml.safe_load(frontmatter_yaml) or {}
        except yaml.YAMLError:
            metadata = {}
        return metadata, body
    return {}, content


def load_project_metadata() -> dict:
    """Load all project metadata from knowledge base."""
    projects = {}

    if not PROJECTS_DIR.exists():
        return projects

    for md_file in PROJECTS_DIR.glob("*.md"):
        try:
            with open(md_file, "r") as f:
                content = f.read()

            metadata, _ = parse_markdown_frontmatter(content)

            slug = md_file.stem.lower().replace("-", "_")
            projects[slug] = metadata
        except Exception:
            continue

    return projects


@router.get("/projects")
async def get_projects():
    """Get all projects combining GitHub data with knowledge base metadata."""
    from app.services.github import github_service

    settings = get_settings()
    projects_metadata = load_project_metadata()

    try:
        github_repos = await github_service.get_repos(
            settings.github_username, sort="updated", per_page=100
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")

    combined_projects = []
    for repo in github_repos:
        repo_name = repo.get("name", "").lower().replace("-", "_").replace(" ", "_")

        metadata = projects_metadata.get(repo_name, {})

        combined = {
            "id": repo.get("id"),
            "name": repo.get("name"),
            "full_name": repo.get("full_name"),
            "description": repo.get("description"),
            "html_url": repo.get("html_url"),
            "homepage": repo.get("homepage"),
            "language": repo.get("language"),
            "stargazers_count": repo.get("stargazers_count"),
            "forks_count": repo.get("forks_count"),
            "open_issues_count": repo.get("open_issues_count"),
            "watchers_count": repo.get("watchers_count"),
            "size": repo.get("size"),
            "default_branch": repo.get("default_branch"),
            "created_at": repo.get("created_at"),
            "updated_at": repo.get("updated_at"),
            "pushed_at": repo.get("pushed_at"),
            "topics": repo.get("topics", []),
            "license": repo.get("license"),
            "featured": metadata.get("featured", False),
            "technologies": metadata.get("technologies", []),
            "year": metadata.get("year"),
            "awards": metadata.get("awards", []),
            "category": metadata.get("category"),
        }

        combined_projects.append(combined)

    featured = [p for p in combined_projects if p.get("featured")]

    return {
        "projects": combined_projects,
        "featured": featured,
        "total": len(combined_projects),
    }


@router.get("/projects/{project_name}")
async def get_project(project_name: str):
    """Get a specific project by name."""
    from app.services.github import github_service

    settings = get_settings()
    projects_metadata = load_project_metadata()

    slug = project_name.lower().replace("-", "_").replace(" ", "_")
    metadata = projects_metadata.get(slug, {})

    try:
        github_repos = await github_service.get_repos(
            settings.github_username, per_page=100
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {str(e)}")

    for repo in github_repos:
        repo_name = repo.get("name", "").lower().replace("-", "_").replace(" ", "_")
        if repo_name == slug:
            return {
                **repo,
                "featured": metadata.get("featured", False),
                "technologies": metadata.get("technologies", []),
                "year": metadata.get("year"),
                "awards": metadata.get("awards", []),
                "category": metadata.get("category"),
            }

    raise HTTPException(status_code=404, detail="Project not found")
