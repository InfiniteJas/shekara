"""GitHub tools — repos, issues, PRs via Token Vault."""

import json

from langchain_core.tools import tool
import httpx

from auth0_ai_langchain.token_vault import get_credentials_from_token_vault
from app.core.auth0_ai import with_github


GITHUB_API = "https://api.github.com"


def _github_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "Shekara-Agent",
    }


# ── List Repos (Tier C) ──

@with_github
@tool
def github_list_repos(max_results: int = 10) -> str:
    """List the user's GitHub repositories.

    Args:
        max_results: Maximum repos to return (default 10).
    """
    credentials = get_credentials_from_token_vault()
    headers = _github_headers(credentials["access_token"])

    resp = httpx.get(f"{GITHUB_API}/user/repos", headers=headers, params={
        "sort": "updated", "per_page": max_results
    })
    resp.raise_for_status()

    repos = [{
        "name": r["full_name"],
        "description": (r.get("description") or "")[:100],
        "language": r.get("language", ""),
        "stars": r.get("stargazers_count", 0),
        "url": r.get("html_url", ""),
        "private": r.get("private", False),
    } for r in resp.json()]

    return json.dumps({"message": f"Found {len(repos)} repos.", "repos": repos}, indent=2)


# ── List Issues (Tier C) ──

@with_github
@tool
def github_list_issues(repo: str, state: str = "open", max_results: int = 10) -> str:
    """List issues of a GitHub repository.

    Args:
        repo: Full repo name (e.g. 'owner/repo').
        state: Issue state: 'open', 'closed', or 'all'.
        max_results: Maximum issues to return (default 10).
    """
    credentials = get_credentials_from_token_vault()
    headers = _github_headers(credentials["access_token"])

    resp = httpx.get(f"{GITHUB_API}/repos/{repo}/issues", headers=headers, params={
        "state": state, "per_page": max_results
    })
    resp.raise_for_status()

    issues = [{
        "number": i["number"],
        "title": i["title"],
        "state": i["state"],
        "author": i["user"]["login"],
        "created": i["created_at"],
        "labels": [l["name"] for l in i.get("labels", [])],
    } for i in resp.json() if "pull_request" not in i]

    return json.dumps({"message": f"Found {len(issues)} issues.", "issues": issues}, indent=2)


# ── List PRs (Tier C) ──

@with_github
@tool
def github_list_prs(repo: str, state: str = "open", max_results: int = 10) -> str:
    """List pull requests of a GitHub repository.

    Args:
        repo: Full repo name (e.g. 'owner/repo').
        state: PR state: 'open', 'closed', or 'all'.
        max_results: Maximum PRs to return (default 10).
    """
    credentials = get_credentials_from_token_vault()
    headers = _github_headers(credentials["access_token"])

    resp = httpx.get(f"{GITHUB_API}/repos/{repo}/pulls", headers=headers, params={
        "state": state, "per_page": max_results
    })
    resp.raise_for_status()

    prs = [{
        "number": p["number"],
        "title": p["title"],
        "state": p["state"],
        "author": p["user"]["login"],
        "created": p["created_at"],
        "base": p["base"]["ref"],
        "head": p["head"]["ref"],
    } for p in resp.json()]

    return json.dumps({"message": f"Found {len(prs)} pull requests.", "prs": prs}, indent=2)


# ── Create Issue (Tier B) ──

@with_github
@tool
def github_create_issue(repo: str, title: str, body: str = "", labels: str = "") -> str:
    """Create a new issue in a GitHub repository. Requires user consent.

    Args:
        repo: Full repo name (e.g. 'owner/repo').
        title: Issue title.
        body: Issue body/description.
        labels: Comma-separated label names.
    """
    credentials = get_credentials_from_token_vault()
    headers = _github_headers(credentials["access_token"])

    payload: dict = {"title": title, "body": body}
    if labels:
        payload["labels"] = [l.strip() for l in labels.split(",") if l.strip()]

    resp = httpx.post(f"{GITHUB_API}/repos/{repo}/issues", headers=headers, json=payload)
    resp.raise_for_status()

    issue = resp.json()
    return json.dumps({
        "message": f"Issue #{issue['number']} created in {repo}.",
        "number": issue["number"],
        "url": issue["html_url"],
        "title": issue["title"],
    })
