"""A search request and the provider-independent filters applied to every result."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


def _words(value) -> list[str]:
    if isinstance(value, str):
        value = value.replace("\n", ",").split(",")
    return [w.strip() for w in (value or []) if w and w.strip()]


@dataclass
class Query:
    keywords: str = ""
    location: str = ""
    remote_only: bool = False
    must_include: list[str] = field(default_factory=list)  # at least one must appear
    exclude: list[str] = field(default_factory=list)  # none may appear
    max_age_days: int = 0  # 0 = any age
    pages: int = 1
    providers: list[str] = field(default_factory=list)  # empty = every configured provider

    @classmethod
    def from_dict(cls, data: dict) -> "Query":
        return cls(
            keywords=str(data.get("keywords") or "").strip(),
            location=str(data.get("location") or "").strip(),
            remote_only=bool(data.get("remote_only")),
            must_include=_words(data.get("must_include")),
            exclude=_words(data.get("exclude")),
            max_age_days=max(0, int(data.get("max_age_days") or 0)),
            pages=min(5, max(1, int(data.get("pages") or 1))),
            providers=_words(data.get("providers")),
        )

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def parse_date(value: str) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def keep(job: dict, query: Query) -> bool:
    """Apply the filters every provider shares, whatever the API supports natively."""
    text = f"{job['title']} {job.get('snippet', '')} {job.get('location', '')}".lower()
    words = [w for w in re.findall(r"[\w+#.]+", query.keywords.lower()) if len(w) > 2]
    if words and not all(w in text for w in words):  # some APIs return loosely related jobs
        return False
    if query.exclude and any(word.lower() in text for word in query.exclude):
        return False
    if query.must_include and not any(word.lower() in text for word in query.must_include):
        return False
    if query.remote_only and "remote" not in text and "remoto" not in text and "teletrabajo" not in text:
        return False
    if query.max_age_days:
        published = parse_date(job.get("published", ""))
        if published and published < datetime.now(timezone.utc) - timedelta(days=query.max_age_days):
            return False
    return bool(job["title"] and job["url"])
