"""Remotive public remote-jobs API. No key needed, so it works out of the box."""

from __future__ import annotations

from urllib.parse import urlencode

from jobtracker.http import clean, request_json
from jobtracker.providers.base import Provider
from jobtracker.query import Query


class Remotive(Provider):
    name = "remotive"
    label = "Remotive (remote jobs, no key)"
    help_url = "https://remotive.com/api/remote-jobs"

    def search(self, query: Query) -> list[dict]:
        data = request_json("https://remotive.com/api/remote-jobs?" + urlencode({"search": query.keywords, "limit": 50 * query.pages}))
        place = query.location.lower()
        jobs = []
        for job in data.get("jobs") or []:
            region = clean(job.get("candidate_required_location"), 120)
            if place and place not in region.lower() and "worldwide" not in region.lower() and "anywhere" not in region.lower():
                continue
            jobs.append(
                {
                    "title": clean(job.get("title"), 200),
                    "company": clean(job.get("company_name"), 120),
                    "location": f"Remote - {region}" if region else "Remote",
                    "url": (job.get("url") or "").strip(),
                    "snippet": clean(job.get("description")),
                    "published": job.get("publication_date") or "",
                    "salary": clean(job.get("salary"), 80),
                }
            )
        return jobs
