"""Jooble (https://jooble.org/api/about). Free API key, POST JSON search."""

from __future__ import annotations

import os

from jobtracker.http import clean, request_json
from jobtracker.providers.base import Provider
from jobtracker.query import Query


class Jooble(Provider):
    name = "jooble"
    label = "Jooble"
    help_url = "https://jooble.org/api/about"
    env_keys = ("JOOBLE_API_KEY",)

    def search(self, query: Query) -> list[dict]:
        key = os.environ["JOOBLE_API_KEY"].strip()
        keywords = f"{query.keywords} remote".strip() if query.remote_only else query.keywords
        jobs = []
        for page in range(1, query.pages + 1):
            body = {"keywords": keywords, "location": query.location, "page": str(page)}
            data = request_json(f"https://jooble.org/api/{key}", body=body)
            batch = data.get("jobs") or []
            for job in batch:
                jobs.append(
                    {
                        "title": clean(job.get("title"), 200),
                        "company": clean(job.get("company"), 120),
                        "location": clean(job.get("location"), 120),
                        "url": (job.get("link") or "").strip(),
                        "snippet": clean(job.get("snippet")),
                        "published": job.get("updated") or "",
                        "salary": clean(job.get("salary"), 80),
                    }
                )
            if not batch:
                break
        return jobs
