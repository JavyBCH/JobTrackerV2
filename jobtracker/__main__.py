"""python -m jobtracker            -> open the GUI
python -m jobtracker scrape       -> re-run the last search from the terminal (handy for a scheduled task)
"""

from __future__ import annotations

import argparse

from jobtracker import db
from jobtracker.config import load_env
from jobtracker.query import Query
from jobtracker.scraper import run_cv_search, run_search


def main() -> None:
    parser = argparse.ArgumentParser(prog="jobtracker")
    sub = parser.add_subparsers(dest="command")
    gui = sub.add_parser("gui", help="open the web GUI (default)")
    gui.add_argument("--port", type=int, default=8765)
    gui.add_argument("--no-browser", action="store_true")
    scrape = sub.add_parser("scrape", help="run a search and store new jobs")
    scrape.add_argument("-k", "--keywords", help="defaults to the last search made in the GUI")
    scrape.add_argument("-l", "--location")
    scrape.add_argument("--cv", action="store_true", help="search the job titles found in your cv/ folder")
    scrape.add_argument("--remote", action="store_true")
    scrape.add_argument("--exclude", help="comma-separated words to reject")
    scrape.add_argument("--include", help="comma-separated words, at least one must appear")
    scrape.add_argument("--days", type=int, help="max age in days")
    scrape.add_argument("--provider", action="append", help="repeat to pick providers")
    args = parser.parse_args()
    load_env()

    if args.command == "scrape":
        data = dict(db.get_setting("last_query", {}) or {})
        for key, value in (
            ("keywords", args.keywords), ("location", args.location), ("exclude", args.exclude),
            ("must_include", args.include), ("max_age_days", args.days), ("providers", args.provider),
        ):
            if value is not None:
                data[key] = value
        if args.remote:
            data["remote_only"] = True
        result = run_cv_search(Query.from_dict(data)) if args.cv else run_search(Query.from_dict(data))
        for r in result["report"]:
            print(f"{r['provider']}: " + (f"{r['added']} new, {r['known']} already known" if r["ok"] else r["message"]))
        return

    from jobtracker.server import serve

    serve(getattr(args, "port", 8765), not getattr(args, "no_browser", False))


if __name__ == "__main__":
    main()
