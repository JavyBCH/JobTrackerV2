"""Adzuna (https://developer.adzuna.com/). Free app id + key. Set ADZUNA_COUNTRY (default: us)."""

from __future__ import annotations

import os
from urllib.parse import urlencode

from jobtracker.http import clean, request_json
from jobtracker.providers.base import Provider
from jobtracker.query import Query


class Adzuna(Provider):
    name = "adzuna"
    label = "Adzuna"
    help_url = "https://developer.adzuna.com/"
    env_keys = ("ADZUNA_APP_ID", "ADZUNA_APP_KEY")

    def search(self, query: Query) -> list[dict]:
        country = os.environ.get("ADZUNA_COUNTRY", "us").strip().lower() or "us"
        jobs = []
        for page in range(1, query.pages + 1):
            params = {
                "app_id": os.environ["ADZUNA_APP_ID"].strip(),
                "app_key": os.environ["ADZUNA_APP_KEY"].strip(),
                "results_per_page": 30,
                "what": f"{query.keywords} remote".strip() if query.remote_only else query.keywords,
                "where": query.location,
                "sort_by": "date",
            }
            if query.max_age_days:
                params["max_days_old"] = query.max_age_days
            if query.exclude:
                params["what_exclude"] = " ".join(query.exclude)
            data = request_json(f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}?{urlencode(params)}")
            batch = data.get("results") or []
            for job in batch:
                low, high = job.get("salary_min"), job.get("salary_max")
                jobs.append(
                    {
                        "title": clean(job.get("title"), 200),
                        "company": clean((job.get("company") or {}).get("display_name"), 120),
                        "location": clean((job.get("location") or {}).get("display_name"), 120),
                        "url": (job.get("redirect_url") or "").strip(),
                        "snippet": clean(job.get("description")),
                        "published": job.get("created") or "",
                        "salary": f"{int(low):,} - {int(high):,}" if low and high else "",
                    }
                )
            if not batch:
                break
        return jobs
