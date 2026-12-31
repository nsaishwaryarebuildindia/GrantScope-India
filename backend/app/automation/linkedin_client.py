"""Mockable HTTP client for the official LinkedIn Posts API (owned Company Page only).

STRICT POLICY:
- Reads posts published ONLY by the authorized organization URN.
- NO global keyword search.
- NO scraping or unauthorized discovery.
- Never logs bearer tokens, auth headers, or credentials.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote

import httpx

from app.core.config import get_settings

LINKEDIN_POSTS_API_URL = "https://api.linkedin.com/rest/posts"


class LinkedInAPIError(RuntimeError):
    """Sanitized error raised on official LinkedIn API failures."""

    def __init__(self, message: str, *, status_code: int | None = None, error_category: str = "api_error") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_category = error_category


@dataclass(slots=True)
class LinkedInPost:
    """Normalized representation of one post returned by LinkedIn Posts API."""

    post_urn: str
    text: str
    post_url: str | None = None
    published_at: datetime | None = None


def _parse_created_at_ms(value: object) -> datetime | None:
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000.0, tz=timezone.utc)
    return None


def _canonical_post_url(post_urn: str) -> str:
    return f"https://www.linkedin.com/feed/update/{post_urn}"


class LinkedInPostsClient:
    """Official LinkedIn Posts API client using configurable API version headers."""

    def __init__(
        self,
        *,
        api_version: str | None = None,
        timeout_seconds: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_version = (api_version or get_settings().linkedin_api_version).strip()
        self.timeout_seconds = timeout_seconds
        self._injected_client = http_client

    def build_headers(self, access_token: str) -> dict[str, str]:
        if not self.api_version:
            raise LinkedInAPIError(
                "LINKEDIN_API_VERSION is not configured.",
                error_category="misconfigured",
            )
        return {
            "Authorization": f"Bearer {access_token}",
            "Linkedin-Version": self.api_version,
            "X-Restli-Protocol-Version": "2.0.0",
            "Accept": "application/json",
        }

    def list_organization_posts(
        self,
        *,
        organization_urn: str,
        access_token: str,
        count: int = 20,
    ) -> list[LinkedInPost]:
        """Fetch recent posts published by the authorized organization URN."""
        if not organization_urn.startswith("urn:li:organization:"):
            raise LinkedInAPIError(
                "Invalid LinkedIn organization URN format.",
                error_category="invalid_urn",
            )
        if not access_token or not access_token.strip():
            raise LinkedInAPIError(
                "Missing LinkedIn access token.",
                error_category="unauthorized",
            )

        encoded_author = quote(organization_urn, safe="")
        safe_count = max(1, min(int(count), 50))
        url = f"{LINKEDIN_POSTS_API_URL}?author={encoded_author}&q=author&count={safe_count}"
        headers = self.build_headers(access_token)

        try:
            if self._injected_client is not None:
                resp = self._injected_client.get(url, headers=headers, timeout=self.timeout_seconds)
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.get(url, headers=headers)
        except httpx.TimeoutException as exc:
            raise LinkedInAPIError(
                "LinkedIn API request timed out.",
                error_category="timeout",
            ) from exc
        except httpx.RequestError as exc:
            raise LinkedInAPIError(
                f"LinkedIn API network error ({type(exc).__name__}).",
                error_category="network_error",
            ) from exc

        if resp.status_code == 401:
            raise LinkedInAPIError(
                "LinkedIn access token is invalid or expired.",
                status_code=401,
                error_category="unauthorized",
            )
        if resp.status_code == 403:
            raise LinkedInAPIError(
                "Insufficient LinkedIn API permissions for this organization.",
                status_code=403,
                error_category="forbidden",
            )
        if resp.status_code == 429:
            raise LinkedInAPIError(
                "LinkedIn API daily rate limit exceeded.",
                status_code=429,
                error_category="rate_limited",
            )
        if resp.status_code >= 400:
            raise LinkedInAPIError(
                f"LinkedIn API returned HTTP {resp.status_code}.",
                status_code=resp.status_code,
                error_category="api_error",
            )

        payload = resp.json()
        elements = payload.get("elements") if isinstance(payload, dict) else []
        posts: list[LinkedInPost] = []
        if isinstance(elements, list):
            for el in elements:
                if not isinstance(el, dict):
                    continue
                urn = str(el.get("id") or "").strip()
                text = str(el.get("commentary") or "").strip()
                if not urn:
                    continue
                posts.append(
                    LinkedInPost(
                        post_urn=urn,
                        text=text,
                        post_url=_canonical_post_url(urn),
                        published_at=_parse_created_at_ms(el.get("createdAt")),
                    )
                )
        return posts
