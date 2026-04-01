"""MCP server exposing dev assistant tools."""

import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("dev-assistant")


# ---------------------------------------------------------------------------
# File tools
# ---------------------------------------------------------------------------

@mcp.tool()
def read_file(path: str) -> str:
    """Read the contents of a file."""
    return Path(path).expanduser().read_text()


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Write content to a file, creating it if it doesn't exist."""
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"Written {len(content)} characters to {p}"


@mcp.tool()
def list_directory(path: str = ".") -> str:
    """List files and directories at the given path."""
    p = Path(path).expanduser()
    entries = sorted(p.iterdir(), key=lambda e: (e.is_file(), e.name))
    lines = [f"{'DIR ' if e.is_dir() else 'FILE'} {e.name}" for e in entries]
    return "\n".join(lines) if lines else "(empty)"


# ---------------------------------------------------------------------------
# Shell tool
# ---------------------------------------------------------------------------

@mcp.tool()
def run_command(command: str, working_dir: str = ".") -> str:
    """Run a shell command and return its output. Use with care."""
    result = subprocess.run(
        command,
        shell=True,
        cwd=Path(working_dir).expanduser(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = result.stdout
    if result.stderr:
        output += f"\nSTDERR:\n{result.stderr}"
    if result.returncode != 0:
        output += f"\nExit code: {result.returncode}"
    return output or "(no output)"


# ---------------------------------------------------------------------------
# GitHub tools
# ---------------------------------------------------------------------------

def _github_client():
    from github import Github
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise ValueError("GITHUB_TOKEN is not set in .env")
    return Github(token)


@mcp.tool()
def github_list_repos(username: str) -> str:
    """List GitHub repositories for a given username."""
    g = _github_client()
    user = g.get_user(username)
    repos = [f"{r.full_name} — {r.description or 'no description'}" for r in user.get_repos()]
    return "\n".join(repos) if repos else "(no repositories found)"


@mcp.tool()
def github_list_issues(repo: str, state: str = "open") -> str:
    """List issues for a GitHub repo (owner/name). state: open, closed, or all."""
    g = _github_client()
    issues = g.get_repo(repo).get_issues(state=state)
    lines = [f"#{i.number} [{i.state}] {i.title}" for i in issues]
    return "\n".join(lines) if lines else "(no issues found)"


@mcp.tool()
def github_get_issue(repo: str, issue_number: int) -> str:
    """Get details of a specific GitHub issue."""
    g = _github_client()
    issue = g.get_repo(repo).get_issue(issue_number)
    return (
        f"Title: {issue.title}\n"
        f"State: {issue.state}\n"
        f"Author: {issue.user.login}\n"
        f"URL: {issue.html_url}\n\n"
        f"{issue.body or '(no body)'}"
    )


@mcp.tool()
def github_create_comment(repo: str, issue_number: int, body: str) -> str:
    """Post a comment on a GitHub issue or pull request."""
    g = _github_client()
    comment = g.get_repo(repo).get_issue(issue_number).create_comment(body)
    return f"Comment posted: {comment.html_url}"


# ---------------------------------------------------------------------------
# Web search tool
# ---------------------------------------------------------------------------

@mcp.tool()
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web and return top results.

    Uses Tavily when TAVILY_API_KEY is set, otherwise falls back to DuckDuckGo.
    """
    tavily_api_key = os.getenv("TAVILY_API_KEY")
    if tavily_api_key:
        from tavily import TavilyClient
        client = TavilyClient(api_key=tavily_api_key)
        response = client.search(query=query, max_results=max_results)
        results = response.get("results", [])
        if not results:
            return "(no results found)"
        lines = [
            f"{r['title']}\n{r['url']}\n{r.get('content', '')}\n"
            for r in results
        ]
        return "\n---\n".join(lines)

    from duckduckgo_search import DDGS
    results = DDGS().text(query, max_results=max_results)
    if not results:
        return "(no results found)"
    lines = [f"{r['title']}\n{r['href']}\n{r['body']}\n" for r in results]
    return "\n---\n".join(lines)


if __name__ == "__main__":
    mcp.run()
