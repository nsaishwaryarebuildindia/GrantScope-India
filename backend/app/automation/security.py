"""SSRF protection, URL validation, canonicalization, and approved-domain checks."""

import ipaddress
import socket
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
}


class UnsafeURLError(ValueError):
    """Raised when a URL fails SSRF, scheme, or approved-domain policy checks."""


def canonicalize_url(raw_url: str) -> str:
    """Normalize a URL by lowercasing scheme/host, stripping fragments and tracking params."""
    parsed = urlparse(raw_url.strip())
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsafeURLError(f"Unsupported URL scheme: '{scheme or 'empty'}'. Only http/https allowed.")
    host = (parsed.hostname or "").lower()
    if not host:
        raise UnsafeURLError("URL is missing a valid hostname.")

    port = f":{parsed.port}" if parsed.port and parsed.port not in {80, 443} else ""
    netloc = f"{host}{port}"
    path = parsed.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    query = urlencode(sorted(filtered_query))
    return urlunparse((scheme, netloc, path, "", query, ""))


def _is_blocked_ip(ip_text: str) -> bool:
    ip = ipaddress.ip_address(ip_text)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_safe_url(
    raw_url: str,
    *,
    approved_domains: list[str] | None = None,
    resolve_dns: bool = False,
) -> str:
    """Validate URL against SSRF rules and optional domain allowlist.

    Returns the canonicalized URL when safe; raises UnsafeURLError otherwise.
    """
    canonical = canonicalize_url(raw_url)
    parsed = urlparse(canonical)
    host = (parsed.hostname or "").lower()

    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise UnsafeURLError(f"Blocked local hostname: {host}")

    # Direct IP literal check.
    try:
        is_blocked = _is_blocked_ip(host)
    except ValueError:
        is_blocked = False  # Hostname is not a literal IP.
    if is_blocked:
        raise UnsafeURLError(f"Blocked private/reserved IP address: {host}")

    # Domain allowlist check (if provided).
    if approved_domains:
        normalized_allow = [d.strip().lower().lstrip(".") for d in approved_domains if d.strip()]
        if normalized_allow and not any(
            host == allowed or host.endswith(f".{allowed}") for allowed in normalized_allow
        ):
            raise UnsafeURLError(f"Domain '{host}' is not in the approved domain list.")

    # Optional DNS resolution check against private/loopback ranges.
    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, None)
        except socket.gaierror as exc:
            raise UnsafeURLError(f"Unable to resolve hostname: {host}") from exc
        for info in infos:
            ip_str = info[4][0]
            if _is_blocked_ip(ip_str):
                raise UnsafeURLError(f"Hostname '{host}' resolves to blocked IP: {ip_str}")

    return canonical
