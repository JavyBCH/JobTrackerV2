"""SQLite storage for found jobs and the application tracker."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from jobtracker.config import DATA_DIR, DB_PATH

# (id, label). "new" = freshly found; "dismissed" = hidden from the Discover list.
STATUSES = [
    ("new", "New"),
    ("saved", "Saved"),
    ("sent", "Sent"),
    ("interview", "In interview"),
    ("offer", "Offer"),
    ("rejected", "Rejected"),
    ("withdrawn", "Withdrawn"),
    ("dismissed", "Dismissed"),
]
STATUS_IDS = {s for s, _ in STATUSES}
TRACKED = ["saved", "sent", "interview", "offer", "rejected", "withdrawn"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    company TEXT DEFAULT '',
    location TEXT DEFAULT '',
    url TEXT DEFAULT '',
    source TEXT DEFAULT '',
    snippet TEXT DEFAULT '',
    salary TEXT DEFAULT '',
    published TEXT DEFAULT '',
    found_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    notes TEXT DEFAULT '',
    applied_at TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status);
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def fingerprint(job: dict) -> str:
    """Same role at the same company in the same place is one job, whichever API returned it."""
    norm = lambda s: re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
    key = "|".join(norm(job.get(k, "")) for k in ("company", "title", "location"))
    if not norm(job.get("company")):
        key += "|" + (job.get("url") or "")
    return hashlib.sha1(key.encode()).hexdigest()


@contextmanager
def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def add_jobs(jobs: list[dict], source: str) -> tuple[int, int]:
    """Insert unseen jobs as 'new'. Returns (added, already_known). Existing rows keep their status."""
    added = known = 0
    with connect() as conn:
        for job in jobs:
            stamp = now()
            cur = conn.execute(
                "INSERT OR IGNORE INTO jobs (fingerprint,title,company,location,url,source,snippet,salary,published,found_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    fingerprint(job), job["title"], job.get("company", ""), job.get("location", ""), job["url"],
                    job.get("source") or source, job.get("snippet", ""), job.get("salary", ""),
                    job.get("published", ""), stamp, stamp,
                ),
            )
            if cur.rowcount:
                added += 1
            else:
                known += 1
    return added, known


def add_manual(data: dict) -> dict:
    """Log an application made outside the app (status defaults to 'sent')."""
    status = data.get("status") if data.get("status") in STATUS_IDS else "sent"
    job = {
        "title": (data.get("title") or "").strip(),
        "company": (data.get("company") or "").strip(),
        "location": (data.get("location") or "").strip(),
        "url": (data.get("url") or "").strip(),
        "source": "manual",
    }
    if not job["title"]:
        raise ValueError("A job title is required.")
    stamp = now()
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO jobs (fingerprint,title,company,location,url,source,notes,found_at,updated_at,status,applied_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                fingerprint(job) if job["company"] else hashlib.sha1(f"{stamp}{job['title']}".encode()).hexdigest(),
                job["title"], job["company"], job["location"], job["url"], "manual",
                data.get("notes", ""), stamp, stamp, status, stamp if status == "sent" else "",
            ),
        )
        conn.execute("INSERT INTO history (job_id,status,at) VALUES (?,?,?)", (cur.lastrowid, status, stamp))
        return get_job(conn, cur.lastrowid)


def _row(conn, row) -> dict:
    job = dict(row)
    job["history"] = [dict(h) for h in conn.execute("SELECT status, at FROM history WHERE job_id=? ORDER BY id", (row["id"],))]
    return job


def get_job(conn, job_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return _row(conn, row) if row else None


def list_jobs(statuses: list[str] | None = None, text: str = "") -> list[dict]:
    sql, args = "SELECT * FROM jobs", []
    clauses = []
    if statuses:
        clauses.append(f"status IN ({','.join('?' * len(statuses))})")
        args += statuses
    if text:
        clauses.append("(title LIKE ? OR company LIKE ? OR location LIKE ? OR notes LIKE ?)")
        args += [f"%{text}%"] * 4
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY updated_at DESC, id DESC" if statuses and set(statuses) <= set(TRACKED) else " ORDER BY found_at DESC, id DESC"
    with connect() as conn:
        return [_row(conn, r) for r in conn.execute(sql, args)]


def update_job(job_id: int, changes: dict) -> dict | None:
    with connect() as conn:
        current = get_job(conn, job_id)
        if not current:
            return None
        stamp = now()
        if "notes" in changes:
            conn.execute("UPDATE jobs SET notes=?, updated_at=? WHERE id=?", (str(changes["notes"]), stamp, job_id))
        status = changes.get("status")
        if status:
            if status not in STATUS_IDS:
                raise ValueError(f"Unknown status: {status}")
            if status != current["status"]:
                applied = current["applied_at"] or (stamp if status in ("sent", "interview", "offer", "rejected") else "")
                conn.execute("UPDATE jobs SET status=?, applied_at=?, updated_at=? WHERE id=?", (status, applied, stamp, job_id))
                conn.execute("INSERT INTO history (job_id,status,at) VALUES (?,?,?)", (job_id, status, stamp))
        return get_job(conn, job_id)


def delete_job(job_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))


def counts() -> dict:
    with connect() as conn:
        return {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) n FROM jobs GROUP BY status")}


def get_setting(key: str, default=None):
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_setting(key: str, value) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO settings (key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))
