"""Profiles: who you are, saved once, used everywhere.

A profile holds the details forms keep asking for (name, email, phone,
LinkedIn, address, socials...). It powers two things:

1. Template variables in snippets — ``{{profile.phone}}`` in a snippet is
   replaced with the active profile's phone at paste time, so personal
   data never lives in snippet code or a public repo.
2. "Fill this page" — the browser extension fills a web form from the
   active profile (see extension/ and app/fill_server.py).

Profiles live ONLY in %APPDATA%\\TNetSnipKeys\\profiles.json on this
computer. They are never uploaded anywhere by SnipKeys.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .storage import data_dir

# (key, label, group) — the editor renders these in order, grouped.
PROFILE_FIELDS: list[tuple[str, str, str]] = [
    ("first_name", "First name", "About you"),
    ("last_name", "Last name", "About you"),
    ("email", "Email", "About you"),
    ("phone", "Phone", "About you"),
    ("linkedin", "LinkedIn profile URL", "Links"),
    ("website", "Website / portfolio", "Links"),
    ("company", "Company", "Work"),
    ("job_title", "Job title", "Work"),
    ("street_address", "Street address", "Home address"),
    ("address_line2", "Address line 2 (apt, suite…)", "Home address"),
    ("city", "City", "Home address"),
    ("state", "State / province", "Home address"),
    ("zip", "ZIP / postal code", "Home address"),
    ("country", "Country", "Home address"),
    ("twitter", "X / Twitter", "Social"),
    ("instagram", "Instagram", "Social"),
    ("facebook", "Facebook", "Social"),
    ("youtube", "YouTube", "Social"),
    ("github", "GitHub", "Social"),
]
FIELD_KEYS = [k for k, _label, _group in PROFILE_FIELDS]
FIELD_LABELS = {k: label for k, label, _g in PROFILE_FIELDS}
# Derived values, available as template variables and to the extension.
DERIVED_KEYS = ["full_name", "full_address"]
ALL_KEYS = FIELD_KEYS + DERIVED_KEYS


@dataclass
class Profile:
    name: str = "Personal"          # profile name, e.g. "Personal" / "Job hunt"
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    website: str = ""
    company: str = ""
    job_title: str = ""
    street_address: str = ""
    address_line2: str = ""
    city: str = ""
    state: str = ""
    zip: str = ""
    country: str = ""
    twitter: str = ""
    instagram: str = ""
    facebook: str = ""
    youtube: str = ""
    github: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.first_name.strip(),
                                    self.last_name.strip()) if p)

    @property
    def full_address(self) -> str:
        street = ", ".join(p for p in (self.street_address.strip(),
                                       self.address_line2.strip()) if p)
        city_state = ", ".join(p for p in (self.city.strip(),
                                           self.state.strip()) if p)
        tail = " ".join(p for p in (city_state, self.zip.strip()) if p)
        return ", ".join(p for p in (street, tail, self.country.strip()) if p)

    def value(self, key: str) -> str:
        if key == "full_name":
            return self.full_name
        if key == "full_address":
            return self.full_address
        return str(getattr(self, key, "") or "")

    def values(self) -> dict:
        """Every value incl. derived — for templates and the extension."""
        out = {k: self.value(k) for k in ALL_KEYS}
        out["profile_name"] = self.name
        return out

    def missing(self, keys: list[str] | None = None) -> list[str]:
        """Keys (default: the core set) that are still empty."""
        keys = keys or ["first_name", "last_name", "email", "phone",
                        "linkedin", "full_address"]
        return [k for k in keys if not self.value(k).strip()]

    def completeness(self) -> tuple[int, int]:
        filled = sum(1 for k in FIELD_KEYS if self.value(k).strip())
        return filled, len(FIELD_KEYS)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: str(v) for k, v in (data or {}).items()
                 if k in known and v is not None}
        clean.setdefault("name", "Personal")
        return cls(**clean)


# --------------------------------------------------------------------------
# Template variables: {{profile.phone}} etc.
# --------------------------------------------------------------------------

_TEMPLATE_RE = re.compile(r"\{\{\s*profile\.([a-z_]+)\s*\}\}")
# Friendly aliases people naturally type.
ALIASES = {
    "name": "full_name",
    "address": "full_address",
    "zip_code": "zip",
    "postal_code": "zip",
    "x": "twitter",
    "title": "job_title",
}


def find_template_vars(text: str) -> list[str]:
    return _TEMPLATE_RE.findall(text or "")


def resolve_templates(text: str, profile: Profile | None) -> tuple[str, list[str]]:
    """Replace {{profile.*}} with active-profile values.

    Returns (resolved_text, missing_keys). A variable whose profile value
    is empty (or unknown) is reported in missing_keys and left in place —
    the engine then BLOCKS the paste and tells the user what to fill in,
    rather than pasting a raw {{...}} or an empty gap into an email.
    """
    missing: list[str] = []

    def repl(match: re.Match) -> str:
        raw_key = match.group(1)
        key = ALIASES.get(raw_key, raw_key)
        value = profile.value(key).strip() if profile else ""
        if not value:
            if key not in missing:
                missing.append(key)
            return match.group(0)
        return value

    return _TEMPLATE_RE.sub(repl, text or ""), missing


def describe_missing(keys: list[str]) -> str:
    labels = [FIELD_LABELS.get(k, k.replace("_", " ")) for k in keys]
    return ", ".join(labels)


# --------------------------------------------------------------------------
# Storage: profiles.json next to snippets.json
# --------------------------------------------------------------------------

def profiles_path() -> Path:
    return data_dir() / "profiles.json"


@dataclass
class ProfileStore:
    profiles: list[Profile] = field(default_factory=list)
    active_id: str = ""
    path: Path = field(default_factory=profiles_path)

    @classmethod
    def load(cls, path: Path | None = None) -> "ProfileStore":
        path = Path(path) if path else profiles_path()
        if not path.exists():
            first = Profile(name="Personal")
            store = cls(profiles=[first], active_id=first.id, path=path)
            store.save()
            return store
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            try:
                path.replace(path.with_suffix(".json.broken"))
            except OSError:
                pass
            first = Profile(name="Personal")
            store = cls(profiles=[first], active_id=first.id, path=path)
            store.save()
            return store
        return cls.from_dict(data, path=path)

    @classmethod
    def from_dict(cls, data: dict, path: Path | None = None) -> "ProfileStore":
        profiles = [Profile.from_dict(p) for p in (data or {}).get("profiles") or []]
        if not profiles:
            profiles = [Profile(name="Personal")]
        active = (data or {}).get("active_id") or ""
        if active not in {p.id for p in profiles}:
            active = profiles[0].id
        return cls(profiles=profiles, active_id=active,
                   path=Path(path) if path else profiles_path())

    def to_dict(self) -> dict:
        return {"app": "TNetSnipKeys", "kind": "profiles", "version": 1,
                "active_id": self.active_id,
                "profiles": [p.to_dict() for p in self.profiles]}

    def save(self) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self.to_dict(), fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return self.path

    @property
    def active(self) -> Profile:
        for p in self.profiles:
            if p.id == self.active_id:
                return p
        return self.profiles[0]

    def set_active(self, profile_id: str) -> Profile:
        if profile_id in {p.id for p in self.profiles}:
            self.active_id = profile_id
            self.save()
        return self.active

    def add(self, name: str) -> Profile:
        profile = Profile(name=name.strip() or "New profile")
        self.profiles.append(profile)
        self.active_id = profile.id
        self.save()
        return profile

    def duplicate(self, profile_id: str) -> Profile | None:
        src = next((p for p in self.profiles if p.id == profile_id), None)
        if src is None:
            return None
        clone = Profile.from_dict({**src.to_dict(), "name": src.name + " copy"})
        clone.id = uuid.uuid4().hex[:12]
        self.profiles.append(clone)
        self.active_id = clone.id
        self.save()
        return clone

    def delete(self, profile_id: str) -> bool:
        if len(self.profiles) <= 1:
            return False  # always keep at least one profile
        before = len(self.profiles)
        self.profiles = [p for p in self.profiles if p.id != profile_id]
        if len(self.profiles) == before:
            return False
        if self.active_id == profile_id:
            self.active_id = self.profiles[0].id
        self.save()
        return True
