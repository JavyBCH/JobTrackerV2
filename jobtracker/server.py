"""Local web server: JSON API plus the single-page GUI. Bound to 127.0.0.1 only."""

from __future__ import annotations

import json
import os
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from jobtracker import cv, db
from jobtracker.config import save_env
from jobtracker.providers import all_providers
from jobtracker.query import Query
from jobtracker.scraper import run_cv_search, run_search

STATIC = Path(__file__).parent / "static"
EXTRA_ENV = {"ADZUNA_COUNTRY"}
MAX_BODY = 20 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    server_version = "JobTracker"

    def log_message(self, *args):  # keep the terminal quiet
        pass

    # --- plumbing -------------------------------------------------------
    def _send(self, code: int, payload, content_type: str = "application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _local_only(self) -> bool:
        """Reject DNS-rebinding and cross-site requests: only this machine's own page may call the API."""
        host = (self.headers.get("Host") or "").split(":")[0]
        origin = self.headers.get("Origin")
        if host not in ("127.0.0.1", "localhost"):
            return False
        return not origin or urlparse(origin).hostname in ("127.0.0.1", "localhost")

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("That request is too large (limit 20 MB).")
        return json.loads(self.rfile.read(length) or b"{}") if length else {}

    def _dispatch(self, method: str):
        if not self._local_only():
            return self._send(403, {"error": "Forbidden"})
        url = urlparse(self.path)
        try:
            if method == "GET" and not url.path.startswith("/api/"):
                return self._static(url.path)
            if method != "GET" and "application/json" not in (self.headers.get("Content-Type") or ""):
                return self._send(415, {"error": "JSON required"})
            result = self._route(method, url.path, parse_qs(url.query))
            return self._send(200, result)
        except LookupError as exc:
            return self._send(404, {"error": str(exc) or "Not found"})
        except (ValueError, KeyError, TypeError) as exc:
            return self._send(400, {"error": str(exc) or "Bad request"})
        except Exception as exc:
            return self._send(500, {"error": f"{exc.__class__.__name__}: {exc}"})

    do_GET = lambda self: self._dispatch("GET")
    do_POST = lambda self: self._dispatch("POST")
    do_PATCH = lambda self: self._dispatch("PATCH")
    do_DELETE = lambda self: self._dispatch("DELETE")

    def _static(self, path: str):
        if path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
        raise LookupError("Not found")

    # --- API ------------------------------------------------------------
    def _route(self, method: str, path: str, qs: dict):
        if path == "/api/state" and method == "GET":
            providers = [p.info() for p in all_providers().values()]
            return {
                "statuses": [{"id": i, "label": l} for i, l in db.STATUSES],
                "counts": db.counts(),
                "providers": providers,
                "last_query": db.get_setting("last_query", {}),
                "adzuna_country": os.environ.get("ADZUNA_COUNTRY", ""),
            }
        if path == "/api/jobs" and method == "GET":
            statuses = [s for s in (qs.get("status", [""])[0]).split(",") if s]
            jobs = db.list_jobs(statuses, qs.get("q", [""])[0].strip())
            skills = cv.profile()["skills"]
            if skills:
                for job in jobs:
                    job["match"] = cv.match(job, skills)
                if statuses == ["new"]:
                    jobs.sort(key=lambda j: -len(j["match"]))  # stable: newest first within equal scores
            return {"jobs": jobs, "counts": db.counts()}
        if path == "/api/cv" and method == "GET":
            return cv.profile()
        if path == "/api/cv" and method == "POST":
            body = self._body()
            cv.save_upload(str(body.get("filename") or ""), str(body.get("data") or ""))
            return cv.profile()
        if path == "/api/jobs" and method == "POST":
            return db.add_manual(self._body())
        match = re.fullmatch(r"/api/jobs/(\d+)", path)
        if match:
            job_id = int(match.group(1))
            if method == "PATCH":
                job = db.update_job(job_id, self._body())
                if not job:
                    raise LookupError("No such job")
                return job
            if method == "DELETE":
                db.delete_job(job_id)
                return {"ok": True}
        if path == "/api/search" and method == "POST":
            return run_search(Query.from_dict(self._body()))
        if path == "/api/search_cv" and method == "POST":
            body = self._body()
            return run_cv_search(Query.from_dict(body), body.get("titles"))
        if path == "/api/settings" and method == "POST":
            allowed = {k for p in all_providers().values() for k in p.env_keys} | EXTRA_ENV
            values = {k: str(v).strip() for k, v in (self._body().get("env") or {}).items() if k in allowed and str(v).strip() != "••••"}
            if any(re.search(r"[\r\n]", v) for v in values.values()):
                raise ValueError("Invalid value")
            save_env(values)
            return {"ok": True, "providers": [p.info() for p in all_providers().values()]}
        raise LookupError("Not found")


def serve(port: int = 8765, open_browser: bool = True) -> None:
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port busy: pick a free one
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"JobTracker is running at {url}\nPress Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()
