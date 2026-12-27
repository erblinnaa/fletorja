"""Ruan përgjigjet e AI sipas përmbajtjes, që i njëjti tekst të mos përpunohet dy herë.

Cache-i është i veçantë për çdo student.
"""

import hashlib

from .extensions import db
from .models import AICacheEntry, content_digest

# Rritet kur ndryshojnë udhëzimet ose kontrollet, që përgjigjet e vjetra të mos përdoren.
VERSION = 1


def cache_key(content: str, *parts) -> str:
    text = "|".join([str(VERSION), *map(str, parts), content_digest(content)])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _entry(user_id, kind, key):
    return AICacheEntry.query.filter_by(user_id=user_id, kind=kind, key=key).first()


def cached(user_id, kind, key):
    entry = _entry(user_id, kind, key)
    return entry.payload if entry else None


def remember(user_id, kind, key, payload) -> None:
    """Thirret para commit-it të thirrësit."""
    entry = _entry(user_id, kind, key)
    if entry:
        entry.payload = payload
    else:
        db.session.add(AICacheEntry(user_id=user_id, kind=kind, key=key, payload=payload))


def forget(user_id, kind, key) -> None:
    AICacheEntry.query.filter_by(user_id=user_id, kind=kind, key=key).delete()
