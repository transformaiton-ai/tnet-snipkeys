"""Global keyboard engine: abbreviation listener + hotkeys + paste.

Uses the `keyboard` library (low-level Windows hook; no admin needed for
normal apps — see README about elevated windows). All imports are guarded
so the pure logic modules and tests run on Linux.
"""
from __future__ import annotations

import sys
import threading
import time

from . import clipboard_win
from .profiles import describe_missing, resolve_templates
from .snippets import TRIGGER_ABBREV, TRIGGER_HOTKEY, Snippet
from .triggers import (MODIFIER_KEYS, RESET_KEYS, AbbreviationBuffer,
                       key_name_to_char, keyboard_hotkey_name)

IS_WINDOWS = sys.platform.startswith("win")


class Engine:
    """Owns the keyboard hook. GUI supplies callbacks; engine never touches tk.

    is_suppressed() -> True while SnipKeys itself is focused / editing, so
    typing a trigger inside the editor does not expand it.
    on_status(msg)  -> human-readable status for the widget footer.
    """

    def __init__(self, store, is_suppressed=lambda: False, on_status=lambda m: None,
                 profile_provider=lambda: None):
        self.store = store
        # profile_provider() -> active Profile (for {{profile.*}} variables)
        self.profile_provider = profile_provider
        self.is_suppressed = is_suppressed
        self.on_status = on_status
        self.paused = bool(store.settings.get("paused"))
        self.buffer = AbbreviationBuffer()
        self._kb = None
        self._hotkey_handles: list = []
        self._show_hide_handle = None
        self._pasting = threading.Lock()
        self._suppress_until = 0.0
        self.errors: list[str] = []

    # -- lifecycle ---------------------------------------------------------
    def start(self, show_hide_hotkey: str = "", on_show_hide=None) -> bool:
        if not IS_WINDOWS:
            self.on_status("Preview mode (not Windows): shortcuts are inactive.")
            return False
        try:
            import keyboard
        except ImportError:
            self.on_status("Missing 'keyboard' package — run install.bat again.")
            return False
        self._kb = keyboard
        keyboard.on_press(self._on_press)
        self.refresh()
        if show_hide_hotkey and on_show_hide:
            self.set_show_hide_hotkey(show_hide_hotkey, on_show_hide)
        return True

    def stop(self) -> None:
        if self._kb is not None:
            try:
                self._kb.unhook_all()
            except Exception:
                pass
            self._kb = None

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self.buffer.reset()
        self.on_status("Paused — shortcuts are off." if paused else "Listening…")

    def set_show_hide_hotkey(self, normalized: str, callback) -> str | None:
        """Register the global show/hide hotkey. Returns error text or None."""
        if self._kb is None:
            return None
        if self._show_hide_handle is not None:
            try:
                self._kb.remove_hotkey(self._show_hide_handle)
            except Exception:
                pass
            self._show_hide_handle = None
        if not normalized:
            return None
        try:
            self._show_hide_handle = self._kb.add_hotkey(
                keyboard_hotkey_name(normalized), callback, suppress=True)
            return None
        except Exception as exc:
            return f"Could not register show/hide hotkey {normalized}: {exc}"

    def refresh(self) -> None:
        """Re-read snippets: rebuild abbreviation set + re-register hotkeys."""
        abbrevs = [s.trigger for s in self.store.snippets
                   if s.enabled and s.trigger_type == TRIGGER_ABBREV]
        self.buffer.set_triggers(abbrevs)
        self.errors = []
        if self._kb is None:
            return
        for handle in self._hotkey_handles:
            try:
                self._kb.remove_hotkey(handle)
            except Exception:
                pass
        self._hotkey_handles = []
        for snippet in self.store.snippets:
            if not snippet.enabled or snippet.trigger_type != TRIGGER_HOTKEY:
                continue
            try:
                handle = self._kb.add_hotkey(
                    keyboard_hotkey_name(snippet.trigger),
                    lambda s=snippet: self._fire(s, erase=0),
                    suppress=True)
                self._hotkey_handles.append(handle)
            except Exception as exc:
                self.errors.append(f"Hotkey {snippet.trigger} ({snippet.name}) "
                                   f"could not be registered: {exc}")
        if self.errors:
            self.on_status(self.errors[0])

    # -- key handling ------------------------------------------------------
    def _on_press(self, event) -> None:
        if self.paused or time.monotonic() < self._suppress_until:
            return
        try:
            if self.is_suppressed():
                self.buffer.reset()
                return
        except Exception:
            pass
        name = (event.name or "").lower()
        if name in MODIFIER_KEYS:
            return
        # Ctrl/Alt/Win combos are commands, not typing: reset and ignore.
        kb = self._kb
        if kb is not None and (kb.is_pressed("ctrl") or kb.is_pressed("alt")
                               or kb.is_pressed("windows")):
            self.buffer.reset()
            return
        if name == "backspace":
            self.buffer.backspace()
            return
        if name in RESET_KEYS:
            self.buffer.reset()
            return
        shift = bool(kb and kb.is_pressed("shift"))
        char = key_name_to_char(name, shift=shift)
        if char is None:
            self.buffer.reset()
            return
        trigger = self.buffer.feed(char)
        if trigger:
            snippet = next((s for s in self.store.snippets
                            if s.enabled and s.trigger_type == TRIGGER_ABBREV
                            and s.trigger == trigger), None)
            if snippet:
                # Paste from a worker thread: the hook callback must return fast.
                threading.Thread(target=self._fire, args=(snippet, len(trigger)),
                                 daemon=True).start()

    # -- paste -------------------------------------------------------------
    def _fire(self, snippet: Snippet, erase: int) -> None:
        if self.paused:
            return
        # Resolve {{profile.*}} BEFORE erasing anything: if the profile
        # is missing a value, block the paste and say what to fill in —
        # never paste a raw {{...}} into someone's email.
        profile = None
        try:
            profile = self.profile_provider()
        except Exception:
            profile = None
        content, missing = resolve_templates(snippet.content, profile)
        plain, missing_plain = resolve_templates(
            snippet.effective_plain_text(), profile)
        missing = missing or missing_plain
        if missing:
            self.buffer.reset()
            self.on_status(
                f"⚠ '{snippet.trigger}' needs your profile: "
                f"{describe_missing(missing)} is empty. "
                "Open 👤 Profile (or ask ALO) and fill it in — nothing pasted.")
            return
        with self._pasting:
            # Ignore our own synthetic keys (backspaces + Ctrl+V).
            self._suppress_until = time.monotonic() + 1.5
            self.buffer.reset()
            kb = self._kb
            if kb is None:
                return
            previous_text = None
            restore = bool(self.store.settings.get("restore_clipboard", True))
            try:
                if restore:
                    try:
                        previous_text = clipboard_win.get_plain_text()
                    except Exception:
                        previous_text = None
                # Let the final trigger character land in the target app first.
                time.sleep(0.03)
                for _ in range(erase):
                    kb.send("backspace")
                    time.sleep(0.008)
                clipboard_win.set_clipboard(snippet.content_type, content, plain)
                time.sleep(0.03)
                kb.send("ctrl+v")
                self.on_status(f"Pasted: {snippet.name}")
                if restore and previous_text is not None:
                    time.sleep(0.45)  # give the target app time to read the clipboard
                    try:
                        clipboard_win.set_plain_text(previous_text)
                    except Exception:
                        pass
            except Exception as exc:
                self.on_status(f"Paste failed for {snippet.name}: {exc}")
            finally:
                self._suppress_until = time.monotonic() + 0.25
                self.buffer.reset()
