"""JSON storage in %APPDATA%\\TNetSnipKeys (Windows) / ~/.tnet-snipkeys (else).

Atomic writes: write to a temp file in the same folder, then os.replace.
Private snippet data lives only in that folder — never in the program folder.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .snippets import Snippet, starter_snippets

APP_NAME = "TNetSnipKeys"
FORMAT_VERSION = 1

DEFAULT_SETTINGS = {
    "paused": False,
    "restore_clipboard": True,     # put the old clipboard text back after pasting
    "always_on_top": True,
    "show_hide_hotkey": "ctrl+alt+s",
    "start_with_windows": False,
    "overwrite_filled": False,     # Fill-this-page: also replace filled fields?
    "pairing_token": "",           # extension pairing token (local only)
    "server_port": 47821,          # localhost fill-server port
    "alo_endpoint": "",            # optional OpenAI-compatible endpoint
    "alo_model": "",
    "alo_api_key": "",             # local only, never leaves this computer
}


def data_dir() -> Path:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_NAME
    return Path.home() / ".tnet-snipkeys"


def default_path() -> Path:
    return data_dir() / "snippets.json"


@dataclass
class Store:
    snippets: list[Snippet] = field(default_factory=list)
    settings: dict = field(default_factory=lambda: dict(DEFAULT_SETTINGS))
    path: Path = field(default_factory=default_path)

    # -- load / save -------------------------------------------------------
    @classmethod
    def load(cls, path: Path | None = None) -> "Store":
        path = Path(path) if path else default_path()
        if not path.exists():
            store = cls(snippets=starter_snippets(), path=path)
            store.save()
            return store
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # Corrupt file: keep it for forensics, start from starters.
            try:
                path.replace(path.with_suffix(".json.broken"))
            except OSError:
                pass
            store = cls(snippets=starter_snippets(), path=path)
            store.save()
            return store
        settings = dict(DEFAULT_SETTINGS)
        settings.update(data.get("settings") or {})
        snippets = [Snippet.from_dict(s) for s in (data.get("snippets") or [])]
        return cls(snippets=snippets, settings=settings, path=path)

    def to_dict(self) -> dict:
        return {
            "app": APP_NAME,
            "version": FORMAT_VERSION,
            "settings": self.settings,
            "snippets": [s.to_dict() for s in self.snippets],
        }

    def save(self, path: Path | None = None) -> Path:
        target = Path(path) if path else self.path
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            os.replace(tmp, target)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return target

    # -- backup ------------------------------------------------------------
    def export_to(self, path: Path) -> Path:
        return self.save(Path(path))

    @classmethod
    def import_from(cls, path: Path, target: Path | None = None) -> "Store":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "snippets" not in data:
            raise ValueError("That file is not a TNet SnipKeys backup.")
        settings = dict(DEFAULT_SETTINGS)
        settings.update(data.get("settings") or {})
        store = cls(snippets=[Snippet.from_dict(s) for s in data["snippets"]],
                    settings=settings, path=Path(target) if target else default_path())
        store.save()
        return store

    # -- helpers -----------------------------------------------------------
    def get(self, snippet_id: str) -> Snippet | None:
        return next((s for s in self.snippets if s.id == snippet_id), None)

    def duplicate_trigger(self, snippet: Snippet) -> Snippet | None:
        """Another snippet already using the same trigger (same type)."""
        for other in self.snippets:
            if (other.id != snippet.id and other.trigger_type == snippet.trigger_type
                    and other.trigger == snippet.trigger):
                return other
        return None

    def prefix_conflicts(self, snippet: Snippet) -> list[Snippet]:
        """Abbreviations where one is a prefix of the other (shorter fires first)."""
        if snippet.trigger_type != "abbrev":
            return []
        out = []
        for other in self.snippets:
            if other.id == snippet.id or other.trigger_type != "abbrev":
                continue
            a, b = snippet.trigger, other.trigger
            if a != b and (a.startswith(b) or b.startswith(a)):
                out.append(other)
        return out


def export_backup(store: Store, profile_store, path: Path) -> Path:
    """One backup file: snippets + settings + profiles."""
    data = store.to_dict()
    if profile_store is not None:
        data["profiles"] = profile_store.to_dict()
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return target


def import_backup(path: Path, target: Path | None = None):
    """Restore a backup. Returns (Store, profiles_dict_or_None).

    Old v1 backups (snippets only) still import — profiles_dict is None
    and the caller keeps the current profiles untouched.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "snippets" not in data:
        raise ValueError("That file is not a TNet SnipKeys backup.")
    settings = dict(DEFAULT_SETTINGS)
    settings.update(data.get("settings") or {})
    store = Store(snippets=[Snippet.from_dict(s) for s in data["snippets"]],
                  settings=settings,
                  path=Path(target) if target else default_path())
    store.save()
    profiles = data.get("profiles")
    return store, profiles if isinstance(profiles, dict) else None
