"""Cross-campaign deduplication by place_id and email."""
import json
import logging
import os

import portalocker

from config.settings import DATA_DIR

logger = logging.getLogger(__name__)
DEDUP_FILE = os.path.join(DATA_DIR, "dedup_registry.json")


class Deduplicator:
    """Maintains a persistent set of seen place_ids and emails across all campaigns."""

    def __init__(self) -> None:
        self._registry: dict[str, list[str]] = self._load()

    def _load(self) -> dict[str, list[str]]:
        try:
            with open(DEDUP_FILE, encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {"place_ids": [], "emails": []}

    def _save(self) -> None:
        with portalocker.Lock(DEDUP_FILE, "w", timeout=10) as f:
            json.dump(self._registry, f, indent=2)

    def is_duplicate(self, place_id: str, email: str | None = None) -> bool:
        """Return True if either place_id or email has been seen before."""
        if place_id in self._registry["place_ids"]:
            return True
        if email and email.lower() in self._registry["emails"]:
            return True
        return False

    def register(self, place_id: str, email: str | None = None) -> None:
        """Mark a place_id (and optionally email) as seen."""
        if place_id not in self._registry["place_ids"]:
            self._registry["place_ids"].append(place_id)
        if email:
            email_lower = email.lower()
            if email_lower not in self._registry["emails"]:
                self._registry["emails"].append(email_lower)
        self._save()
