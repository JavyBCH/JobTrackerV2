"""Paths, .env handling and the shared User-Agent."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("JOBTRACKER_HOME") or ROOT / "data")
DB_PATH = DATA_DIR / "jobs.db"
CV_DIR = ROOT / "cv"
ENV_PATH = ROOT / ".env"
CUSTOM_PROVIDERS_PATH = DATA_DIR / "custom_providers.json"
USER_AGENT = "JobTracker/1.0 (personal job search tool)"


def load_env() -> None:
    """Load KEY=value pairs from .env without overriding real environment variables."""
    if not ENV_PATH.exists():
        return
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def save_env(values: dict[str, str]) -> None:
    """Write the given keys into .env (keeping the other lines) and into this process."""
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    remaining = dict(values)
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if "=" in line and not line.strip().startswith("#") and key in remaining:
            out.append(f"{key}={remaining.pop(key)}")
        else:
            out.append(line)
    out.extend(f"{key}={value}" for key, value in remaining.items())
    ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")
    for key, value in values.items():
        if value:
            os.environ[key] = value
        else:
            os.environ.pop(key, None)
