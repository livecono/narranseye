"""Client for the PR proxy REST API (Bitbucket Server/DC)."""

import httpx

from app.config import settings
from app.models.finding import Finding
from app.models.review_context import PRInfo, ReviewContext
from app.utils.logging import get_logger

logger = get_logger("clients.pr_api")


class PRApiClient:
    """HTTP client for the PR proxy API that wraps Bitbucket Server/DC."""

    def __init__(self, base_url: str | None = None, token: str | None = None):
        self._base_url = (base_url or settings.pr_api_base_url).rstrip("/")
        self._token = token or settings.pr_api_token
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={"Authorization": f"Bearer {self._token}"},
            timeout=30.0,
        )

    async def get_pr_info(self, project_key: str, repo_slug: str, pr_id: int) -> PRInfo:
        """Fetch PR metadata."""
        resp = await self._client.get(
            f"/projects/{project_key}/repos/{repo_slug}/pull-requests/{pr_id}"
        )
        resp.raise_for_status()
        data = resp.json()
        return PRInfo(
            project_key=project_key,
            repo_slug=repo_slug,
            pr_id=pr_id,
            title=data.get("title", ""),
            description=data.get("description", ""),
            author=data.get("author", {}).get("user", {}).get("displayName", ""),
            source_branch=data.get("fromRef", {}).get("displayId", ""),
            target_branch=data.get("toRef", {}).get("displayId", ""),
        )

    async def get_pr_diff(self, project_key: str, repo_slug: str, pr_id: int) -> str:
        """Fetch the unified diff for a PR."""
        resp = await self._client.get(
            f"/projects/{project_key}/repos/{repo_slug}/pull-requests/{pr_id}/diff",
            headers={"Accept": "text/plain"},
        )
        resp.raise_for_status()
        return resp.text

    async def get_file_content(
        self, project_key: str, repo_slug: str, pr_id: int, file_path: str
    ) -> str:
        """Fetch the full content of a file at the PR source branch."""
        resp = await self._client.get(
            f"/projects/{project_key}/repos/{repo_slug}/pull-requests/{pr_id}/files/{file_path}",
        )
        resp.raise_for_status()
        return resp.text

    async def submit_review(
        self,
        project_key: str,
        repo_slug: str,
        pr_id: int,
        context: ReviewContext,
    ) -> None:
        """Submit review findings back via the proxy API."""
        comments = []
        for finding in context.final_findings:
            comment: dict = {
                "text": self._format_finding(finding),
                "severity": finding.severity,
            }
            if finding.line_number is not None:
                comment["anchor"] = {
                    "path": finding.file_path,
                    "line": finding.line_number,
                    "lineType": "ADDED",
                }
            comments.append(comment)

        payload = {
            "review_id": context.review_id,
            "summary": context.pr_summary,
            "comments": comments,
        }
        resp = await self._client.post(
            f"/projects/{project_key}/repos/{repo_slug}/pull-requests/{pr_id}/reviews",
            json=payload,
        )
        resp.raise_for_status()
        logger.info("Submitted %d comments for PR#%d", len(comments), pr_id)

    @staticmethod
    def _format_finding(finding: Finding) -> str:
        parts = [f"**[{finding.severity.upper()}]** {finding.title}"]
        parts.append(finding.description)
        if finding.suggestion:
            parts.append(f"\n**Suggested fix:**\n```\n{finding.suggestion}\n```")
        parts.append(f"\n_Source: {finding.source_agent} (confidence: {finding.confidence:.0%})_")
        return "\n\n".join(parts)

    async def close(self) -> None:
        await self._client.aclose()
