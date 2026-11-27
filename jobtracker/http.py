"""Tiny JSON-over-HTTP helpers (standard library only)."""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request

from jobtracker.config import USER_AGENT


def request_json(url: str, *, body: dict | None = None, headers: dict | None = None, method: str | None = None, timeout: float = 30):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    merged = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
    if data is not None:
        merged.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=merged, method=method or ("POST" if data is not None else "GET"))
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean(text: str, limit: int = 400) -> str:
    """Strip HTML tags and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()[:limit]


def describe_error(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        hint = {401: " (check the API key)", 403: " (check the API key)", 429: " (rate limited, try later)"}.get(exc.code, "")
        return f"HTTP {exc.code}{hint}"
    if isinstance(exc, urllib.error.URLError):
        return f"Network error: {exc.reason}"
    return str(exc) or exc.__class__.__name__
