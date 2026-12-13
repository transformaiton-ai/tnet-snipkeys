"""Trigger logic: typed abbreviations + hotkey validation (pure, testable)."""
from __future__ import annotations

import time

# --------------------------------------------------------------------------
# Typed-abbreviation buffer
# --------------------------------------------------------------------------

RESET_KEYS = {
    "enter", "tab", "esc", "escape", "left", "right", "up", "down",
    "home", "end", "page up", "page down", "delete", "insert",
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
}
MODIFIER_KEYS = {
    "ctrl", "left ctrl", "right ctrl", "alt", "left alt", "right alt",
    "shift", "left shift", "right shift", "windows", "left windows",
    "right windows", "cmd", "caps lock", "num lock", "scroll lock",
}

# US-layout shifted characters, for turning key names into typed characters.
SHIFT_MAP = {
    "1": "!", "2": "@", "3": "#", "4": "$", "5": "%", "6": "^", "7": "&",
    "8": "*", "9": "(", "0": ")", "-": "_", "=": "+", "[": "{", "]": "}",
    "\\": "|", ";": ":", "'": '"', ",": "<", ".": ">", "/": "?", "`": "~",
}


def key_name_to_char(name: str, shift: bool = False) -> str | None:
    """Turn a `keyboard`-library key name into the character it typed, or None."""
    if not name:
        return None
    name = name.lower()
    if name == "space":
        return " "
    if len(name) == 1:
        if shift:
            if name.isalpha():
                return name.upper()
            return SHIFT_MAP.get(name, name)
        return name
    return None


class AbbreviationBuffer:
    """Rolling buffer of recently typed characters.

    Feed characters one at a time; after each, the longest enabled trigger
    that is a suffix of the buffer wins. The buffer expires after
    ``timeout`` seconds of inactivity so clicking into another app and
    typing the tail of a trigger later does not fire it (mouse clicks
    cannot be seen by the keyboard hook).
    """

    def __init__(self, triggers=(), timeout: float = 8.0, clock=time.monotonic):
        self.timeout = timeout
        self._clock = clock
        self._buffer = ""
        self._last = 0.0
        self.set_triggers(triggers)

    def set_triggers(self, triggers) -> None:
        # Longest first so the longest match wins.
        self._triggers = sorted({t for t in triggers if t}, key=len, reverse=True)
        self._max_len = max((len(t) for t in self._triggers), default=0)
        self._buffer = self._buffer[-self._max_len:] if self._max_len else ""

    @property
    def buffer(self) -> str:
        return self._buffer

    def reset(self) -> None:
        self._buffer = ""

    def backspace(self) -> None:
        self._buffer = self._buffer[:-1]
        self._last = self._clock()

    def feed(self, char: str) -> str | None:
        """Add one typed character; return the matched trigger or None."""
        if not char or len(char) != 1 or not self._max_len:
            return None
        now = self._clock()
        if self._buffer and (now - self._last) > self.timeout:
            self._buffer = ""
        self._last = now
        self._buffer = (self._buffer + char)[-self._max_len:]
        for trigger in self._triggers:  # longest first
            if self._buffer.endswith(trigger):
                self._buffer = ""
                return trigger
        return None


def validate_abbreviation(trigger: str) -> tuple[bool, str]:
    """(ok, message). Message is a warning even when ok, or the error."""
    t = (trigger or "").strip()
    if len(t) < 2:
        return False, "A typed shortcut needs at least 2 characters (e.g. ;;name or 111)."
    if len(t) > 40:
        return False, "Keep a typed shortcut to 40 characters or fewer."
    if any(c in t for c in "\r\n\t"):
        return False, "A typed shortcut cannot contain Enter or Tab."
    if " " in t:
        return False, "No spaces in a typed shortcut — use something like ;;name."
    if t.isdigit() or len(t) <= 3:
        return True, (f"Heads up: '{t}' will fire every time you type it, even inside a "
                      f"longer number or word (typing 9111 would trigger 111). "
                      f"A prefix like ;; or zz is safer — but '{t}' is allowed.")
    return True, ""


# --------------------------------------------------------------------------
# Hotkeys
# --------------------------------------------------------------------------

_MOD_ALIASES = {"control": "ctrl", "ctl": "ctrl", "option": "alt",
                "super": "win", "windows": "win", "cmd": "win", "command": "win"}
_MOD_ORDER = ["ctrl", "alt", "shift", "win"]
_NAMED_KEYS = (
    {f"f{i}" for i in range(1, 13)}
    | {"space", "enter", "tab", "esc", "backspace", "delete", "insert",
       "home", "end", "pageup", "pagedown", "up", "down", "left", "right",
       "-", "=", "[", "]", ";", "'", ",", ".", "/", "\\", "`"}
)
# Combos Windows/apps rely on — never steal these.
RESERVED_HOTKEYS = {
    *(f"ctrl+{c}" for c in "cvxzasy"),          # copy/paste/cut/undo/redo/select-all/save
    "ctrl+p", "ctrl+f", "ctrl+n", "ctrl+o", "ctrl+w", "ctrl+t", "ctrl+q",
    "alt+f4", "alt+tab", "ctrl+alt+delete", "ctrl+shift+esc",
    "win+l", "win+d", "win+e", "win+r", "win+tab",
}


def normalize_hotkey(raw: str) -> str:
    parts = [p.strip().lower() for p in (raw or "").replace(" ", "").split("+") if p.strip()]
    mods, keys = [], []
    for p in parts:
        p = _MOD_ALIASES.get(p, p)
        if p in _MOD_ORDER:
            if p not in mods:
                mods.append(p)
        else:
            keys.append(p)
    mods.sort(key=_MOD_ORDER.index)
    return "+".join(mods + keys)


def validate_hotkey(raw: str) -> tuple[bool, str, str]:
    """Return (ok, normalized, message)."""
    if not (raw or "").strip():
        return False, "", "Type a hotkey, e.g. ctrl+f1 or alt+1 or ctrl+shift+l."
    parts = [p.strip().lower() for p in raw.replace(" ", "").split("+") if p.strip()]
    mods = [_MOD_ALIASES.get(p, p) for p in parts if _MOD_ALIASES.get(p, p) in _MOD_ORDER]
    keys = [p for p in parts if _MOD_ALIASES.get(p, p) not in _MOD_ORDER]
    if len(keys) != 1:
        return False, "", "A hotkey is modifiers plus ONE key, e.g. ctrl+shift+l."
    key = keys[0]
    if not (len(key) == 1 and key.isalnum()) and key not in _NAMED_KEYS:
        return False, "", f"'{key}' is not a key I recognise. Use a letter, number, or F1–F12."
    if not mods and not (key.startswith("f") and key[1:].isdigit()):
        return False, "", ("Add a modifier (Ctrl, Alt, Shift or Win) — a bare letter/number "
                           "would block normal typing. Example: alt+1.")
    normalized = normalize_hotkey(raw)
    if normalized in RESERVED_HOTKEYS:
        return False, normalized, (f"'{normalized}' is reserved by Windows/your apps "
                                   f"(copy, paste, close window…) and cannot be used. "
                                   f"Try adding Shift or Alt, e.g. ctrl+shift+{key}.")
    return True, normalized, ""


def keyboard_hotkey_name(normalized: str) -> str:
    """Name as the `keyboard` library expects it (win -> windows)."""
    return normalized.replace("win+", "windows+")
