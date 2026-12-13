"""Windows clipboard read/write via pywin32 (guarded: importable on Linux).

Rich snippets are written as BOTH:
  * "HTML Format" (CF_HTML) — Outlook/Word/browsers paste the formatting
  * CF_UNICODETEXT — plain fallback for Notepad etc.
"""
from __future__ import annotations

import sys
import time

from .clipboard_html import build_cf_html, html_to_plain_text, parse_cf_html

IS_WINDOWS = sys.platform.startswith("win")
CF_UNICODETEXT = 13

_win32 = None
_html_format_id = None


def _load():
    global _win32, _html_format_id
    if _win32 is None:
        import win32clipboard  # pywin32, Windows only
        _win32 = win32clipboard
        _html_format_id = win32clipboard.RegisterClipboardFormat("HTML Format")
    return _win32


def available() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        _load()
        return True
    except Exception:
        return False


def _open(retries: int = 10):
    """OpenClipboard can fail briefly while another app holds it — retry."""
    cb = _load()
    last = None
    for _ in range(retries):
        try:
            cb.OpenClipboard()
            return cb
        except Exception as exc:  # pywintypes.error
            last = exc
            time.sleep(0.05)
    raise RuntimeError(f"Could not open the Windows clipboard: {last}")


def set_clipboard(content_type: str, content: str, plain_text: str = "") -> None:
    """Put a snippet on the clipboard (HTML + plain fallback, or plain only)."""
    if not IS_WINDOWS:
        raise RuntimeError("Clipboard paste needs Windows (pywin32).")
    cb = _open()
    try:
        cb.EmptyClipboard()
        if content_type == "html":
            plain = plain_text or html_to_plain_text(content)
            cb.SetClipboardData(_html_format_id, build_cf_html(content))
            cb.SetClipboardData(CF_UNICODETEXT, plain)
        else:
            cb.SetClipboardData(CF_UNICODETEXT, content)
    finally:
        cb.CloseClipboard()


def set_plain_text(text: str) -> None:
    if not IS_WINDOWS:
        raise RuntimeError("Clipboard needs Windows (pywin32).")
    cb = _open()
    try:
        cb.EmptyClipboard()
        if text:
            cb.SetClipboardData(CF_UNICODETEXT, text)
    finally:
        cb.CloseClipboard()


def get_plain_text() -> str | None:
    """Current clipboard text, or None if the clipboard holds no text."""
    if not IS_WINDOWS:
        return None
    cb = _open()
    try:
        if cb.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return cb.GetClipboardData(CF_UNICODETEXT)
        return None
    finally:
        cb.CloseClipboard()


def capture_clipboard() -> dict:
    """Read whatever Royal just copied: {'html': fragment|None, 'text': str}.

    This is how a formatted email reply gets saved without writing HTML:
    select it in Outlook/a browser, Ctrl+C, then "Capture from clipboard".
    """
    if not IS_WINDOWS:
        raise RuntimeError("Clipboard capture needs Windows (pywin32).")
    cb = _open()
    try:
        html_fragment = None
        if cb.IsClipboardFormatAvailable(_html_format_id):
            raw = cb.GetClipboardData(_html_format_id)
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "replace")
            html_fragment = parse_cf_html(raw) or None
        text = ""
        if cb.IsClipboardFormatAvailable(CF_UNICODETEXT):
            text = cb.GetClipboardData(CF_UNICODETEXT) or ""
        return {"html": html_fragment, "text": text}
    finally:
        cb.CloseClipboard()
