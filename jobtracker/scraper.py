"""Run one Query against the chosen providers, filter, and store new jobs."""

from __future__ import annotations

from jobtracker import db
from jobtracker.http import describe_error
from jobtracker.providers import all_providers
from jobtracker.query import Query, keep


def run_search(query: Query) -> dict:
    providers = all_providers()
    chosen = query.providers or [name for name, p in providers.items() if p.configured()]
    report = []
    for name in chosen:
        provider = providers.get(name)
        if not provider:
            report.append({"provider": name, "ok": False, "message": "Unknown provider."})
            continue
        if not provider.configured():
            report.append({"provider": name, "ok": False, "message": f"Missing {', '.join(provider.env_keys)}. Add it in Settings."})
            continue
        try:
            found = provider.search(query)
        except Exception as exc:  # one broken API must not stop the others
            report.append({"provider": name, "ok": False, "message": describe_error(exc)})
            continue
        matching = [j for j in found if keep(j, query)]
        added, known = db.add_jobs(matching, name)
        report.append({"provider": name, "ok": True, "fetched": len(found), "matched": len(matching), "added": added, "known": known})
    if not chosen:
        report.append({"provider": "-", "ok": False, "message": "No provider is configured yet. Add an API key in Settings."})
    db.set_setting("last_query", query.to_dict())
    return {"report": report, "added": sum(r.get("added", 0) for r in report)}


def run_cv_search(base: Query, titles: list[str] | None = None) -> dict:
    """One search per job title found in the CV (or the titles given), merged into one report."""
    from jobtracker import cv

    profile = cv.profile()
    titles = [t for t in (titles or profile["titles"][:4]) if t][:6]
    if not titles:
        raise ValueError(profile["error"] or "No CV found. Put your CV in the cv/ folder, or pick job titles to search.")
    merged: dict[str, dict] = {}
    for title in titles:
        query = Query(**{**base.to_dict(), "keywords": title})
        for row in run_search(query)["report"]:
            into = merged.setdefault(row["provider"], row)
            if into is not row and row["ok"] and into["ok"]:
                for k in ("fetched", "matched", "added", "known"):
                    into[k] += row[k]
    db.set_setting("last_query", {**base.to_dict(), "keywords": ""})
    return {"report": list(merged.values()), "added": sum(r.get("added", 0) for r in merged.values()), "titles": titles}
