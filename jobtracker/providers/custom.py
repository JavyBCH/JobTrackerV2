"""Plug in any JSON job API from data/custom_providers.json, no code needed. See the README."""

from __future__ import annotations

import json
import os
import re
from urllib.parse import quote

from jobtracker.config import CUSTOM_PROVIDERS_PATH
from jobtracker.http import clean, request_json
from jobtracker.providers.base import Provider
from jobtracker.query import Query


def dig(data, path: str):
    """Follow a dotted path such as 'data.jobs' or 'company.name' through dicts and lists."""
    for part in filter(None, (path or "").split(".")):
        if isinstance(data, list):
            data = data[int(part)] if part.isdigit() and int(part) < len(data) else None
        elif isinstance(data, dict):
            data = data.get(part)
        else:
            return None
    return data


def _fill(template, values: dict, *, quote_values: bool):
    """Replace {keywords}, {location}, {page} and {ENV_NAME} in strings, recursively."""
    if isinstance(template, str):
        def sub(match):
            key = match.group(1)
            value = values.get(key, os.environ.get(key, ""))
            return quote(str(value)) if quote_values else str(value)
        return re.sub(r"\{(\w+)\}", sub, template)
    if isinstance(template, dict):
        return {k: _fill(v, values, quote_values=False) for k, v in template.items()}
    if isinstance(template, list):
        return [_fill(v, values, quote_values=False) for v in template]
    return template


class CustomProvider(Provider):
    def __init__(self, spec: dict):
        self.spec = spec
        self.name = re.sub(r"\W+", "_", spec["name"].lower())
        self.label = spec.get("label") or spec["name"]
        self.help_url = spec.get("help_url", "")
        self.env_keys = tuple(spec.get("env_keys", ()))

    def search(self, query: Query) -> list[dict]:
        spec, fields, jobs = self.spec, self.spec.get("fields", {}), []
        for page in range(1, query.pages + 1):
            values = {"keywords": query.keywords, "location": query.location, "page": page}
            url = _fill(spec["url"], values, quote_values=True)
            body = _fill(spec["body"], values, quote_values=False) if spec.get("body") is not None else None
            headers = _fill(spec.get("headers", {}), values, quote_values=False)
            data = request_json(url, body=body, headers=headers, method=spec.get("method"))
            batch = dig(data, spec.get("results_path", "")) or []
            for item in batch:
                def get(key):
                    return dig(item, fields.get(key, key))

                jobs.append(
                    {
                        "title": clean(str(get("title") or ""), 200),
                        "company": clean(str(get("company") or ""), 120),
                        "location": clean(str(get("location") or ""), 120),
                        "url": str(get("url") or "").strip(),
                        "snippet": clean(str(get("snippet") or "")),
                        "published": str(get("published") or ""),
                        "salary": clean(str(get("salary") or ""), 80),
                    }
                )
            if not batch:
                break
        return jobs


def load_custom() -> list[Provider]:
    if not CUSTOM_PROVIDERS_PATH.exists():
        return []
    try:
        specs = json.loads(CUSTOM_PROVIDERS_PATH.read_text(encoding="utf-8"))
        return [CustomProvider(spec) for spec in specs if spec.get("name") and spec.get("url")]
    except (ValueError, TypeError):
        return []
