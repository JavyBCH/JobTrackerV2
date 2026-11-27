"""Provider interface. A provider turns a Query into a list of normalised job dicts."""

from __future__ import annotations

import os

from jobtracker.query import Query


class Provider:
    name = ""  # short id used in the database and API
    label = ""  # shown in the GUI
    help_url = ""  # where to get a key
    env_keys: tuple[str, ...] = ()  # environment variables the provider needs

    def configured(self) -> bool:
        return all(os.environ.get(key, "").strip() for key in self.env_keys)

    def search(self, query: Query) -> list[dict]:
        """Return dicts with: title, company, location, url, snippet, published (ISO string), salary."""
        raise NotImplementedError

    def info(self) -> dict:
        return {
            "name": self.name,
            "label": self.label,
            "help_url": self.help_url,
            "env_keys": list(self.env_keys),
            "configured": self.configured(),
        }
