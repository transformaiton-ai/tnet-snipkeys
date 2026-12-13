"""Windows CF_HTML clipboard format: build and parse (pure, testable anywhere).

CF_HTML layout (Microsoft spec)::

    Version:0.9\r\n
    StartHTML:00000097\r\n
    EndHTML:00000199\r\n
    StartFragment:00000131\r\n
    EndFragment:00000165\r\n
    <html><body><!--StartFragment-->...<!--EndFragment--></body></html>

All four offsets are *byte* offsets (UTF-8) from the start of the payload,
zero-padded to 8 digits so the header length is fixed and computable.
"""
from __future__ import annotations

import html as _html
import re
from html.parser import HTMLParser

_HEADER_TEMPLATE = (
    "Version:0.9\r\n"
    "StartHTML:{start_html:08d}\r\n"
    "EndHTML:{end_html:08d}\r\n"
    "StartFragment:{start_fragment:08d}\r\n"
    "EndFragment:{end_fragment:08d}\r\n"
)
_PREFIX = "<html><body><!--StartFragment-->"
_SUFFIX = "<!--EndFragment--></body></html>"


def build_cf_html(fragment_html: str) -> bytes:
    """Wrap an HTML fragment in a CF_HTML payload with correct byte offsets."""
    fragment = fragment_html or ""
    # Header length is fixed because every offset is padded to 8 digits.
    header_len = len(_HEADER_TEMPLATE.format(
        start_html=0, end_html=0, start_fragment=0, end_fragment=0).encode("utf-8"))
    start_html = header_len
    start_fragment = start_html + len(_PREFIX.encode("utf-8"))
    end_fragment = start_fragment + len(fragment.encode("utf-8"))
    end_html = end_fragment + len(_SUFFIX.encode("utf-8"))
    header = _HEADER_TEMPLATE.format(
        start_html=start_html, end_html=end_html,
        start_fragment=start_fragment, end_fragment=end_fragment)
    return (header + _PREFIX + fragment + _SUFFIX).encode("utf-8")


def _header_offset(payload: bytes, key: str) -> int | None:
    m = re.search(rb"(?im)^" + key.encode() + rb":\s*(\d+)", payload[:1024])
    return int(m.group(1)) if m else None


def parse_cf_html(payload: bytes | str) -> str:
    """Extract the HTML fragment from a CF_HTML payload.

    Prefers the StartFragment/EndFragment byte offsets; falls back to the
    <!--StartFragment--> markers; finally returns the whole body text.
    Returns "" for empty/unparseable input.
    """
    if not payload:
        return ""
    if isinstance(payload, str):
        payload = payload.encode("utf-8", "replace")
    # Markers first: some producers add header lines (SourceURL) and their
    # offsets have been seen stale; the markers are unambiguous.
    text = payload.decode("utf-8", "replace")
    m = re.search(r"<!--StartFragment-->(.*?)<!--EndFragment-->", text, re.S | re.I)
    if m:
        return m.group(1)
    start = _header_offset(payload, "StartFragment")
    end = _header_offset(payload, "EndFragment")
    if start is not None and end is not None and 0 <= start < end <= len(payload):
        return payload[start:end].decode("utf-8", "replace")
    # Last resort: strip the header lines and return what is left.
    body = re.sub(r"(?im)^(Version|StartHTML|EndHTML|StartFragment|EndFragment|SourceURL):.*\r?\n", "", text)
    return body.strip()


class _TextExtractor(HTMLParser):
    _BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self._skip += 1
        elif tag == "br":
            self.parts.append("\n")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag == "a":
            href = dict(attrs).get("href", "")
            self._href = href
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self._skip:
            self._skip -= 1
        elif tag == "a":
            href = getattr(self, "_href", "")
            if href and not href.startswith(("mailto:", "#")):
                # Keep the URL visible in the plain-text fallback.
                if href not in "".join(self.parts[-3:]):
                    self.parts.append(f" ({href})")
            self._href = ""
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_plain_text(fragment_html: str) -> str:
    """Best-effort plain-text version of an HTML fragment (clipboard fallback)."""
    if not fragment_html:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(fragment_html)
        parser.close()
        text = "".join(parser.parts)
    except Exception:
        text = re.sub(r"<[^>]+>", " ", fragment_html)
        text = _html.unescape(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()
