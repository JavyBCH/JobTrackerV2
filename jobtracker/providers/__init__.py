"""Provider registry. To add a built-in source, subclass Provider and list it here."""

from __future__ import annotations

from jobtracker.providers.adzuna import Adzuna
from jobtracker.providers.base import Provider
from jobtracker.providers.custom import load_custom
from jobtracker.providers.jooble import Jooble
from jobtracker.providers.remotive import Remotive


def all_providers() -> dict[str, Provider]:
    providers = [Jooble(), Adzuna(), Remotive(), *load_custom()]
    return {p.name: p for p in providers}
