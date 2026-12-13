"""Snippet model + first-run starter snippets.

NO personal data in code: starters use {{profile.*}} template variables
(see app/profiles.py), resolved from the user's local profile at paste
time. The only number hard-coded is the public Text-AI CTA number.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field

from .clipboard_html import html_to_plain_text

TRIGGER_ABBREV = "abbrev"
TRIGGER_HOTKEY = "hotkey"
CONTENT_TEXT = "text"
CONTENT_HTML = "html"


@dataclass
class Snippet:
    name: str
    trigger_type: str = TRIGGER_ABBREV      # "abbrev" | "hotkey"
    trigger: str = ""
    content_type: str = CONTENT_TEXT        # "text" | "html"
    content: str = ""
    plain_text: str = ""                    # fallback for html snippets
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def effective_plain_text(self) -> str:
        if self.content_type == CONTENT_HTML:
            return self.plain_text or html_to_plain_text(self.content)
        return self.content

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Snippet":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in (data or {}).items() if k in known}
        clean.setdefault("name", "Untitled")
        if clean.get("trigger_type") not in (TRIGGER_ABBREV, TRIGGER_HOTKEY):
            clean["trigger_type"] = TRIGGER_ABBREV
        if clean.get("content_type") not in (CONTENT_TEXT, CONTENT_HTML):
            clean["content_type"] = CONTENT_TEXT
        return cls(**clean)


SIGNATURE_HTML = (
    '<div style="font-family:Calibri,Arial,sans-serif;font-size:11pt;color:#1E1B3A">'
    'Best regards,<br>'
    '<b style="color:#2F6BF0">{{profile.full_name}}</b><br>'
    '{{profile.job_title}} — {{profile.company}}<br>'
    '<a href="{{profile.website}}" style="color:#2F6BF0">{{profile.website}}</a>'
    ' &nbsp;|&nbsp; {{profile.phone}}<br>'
    '<a href="https://transformaiton.com/book-a-meeting/" style="color:#2F6BF0">'
    'Book a free 30-minute call</a>'
    '</div>'
)

LEAD_REPLY = """Hi [Name],

Thanks for reaching out. I help small and medium businesses put AI to work in practical ways — automating repetitive tasks, answering leads faster, and saving hours every week.

The best next step is a free 30-minute call. I'll ask about your business, show you where AI can save you time and money, and you'll leave with a clear plan — no pressure either way.

You can pick a time here: https://transformaiton.com/book-a-meeting/

Or just reply with a couple of times that work for you.

Best regards,
{{profile.full_name}}
{{profile.company}} — {{profile.website}}
{{profile.phone}}"""

JOB_REPLY = """Hello [Name],

Thank you for getting in touch about the role. I'd be glad to talk about how my background fits what you're looking for — you can see more about me here: {{profile.linkedin}}

I'm available for a call this week. Please let me know a time that works for you, or book directly here: https://transformaiton.com/book-a-meeting/

Best regards,
{{profile.full_name}}
{{profile.phone}}
{{profile.website}}"""


def starter_snippets() -> list[Snippet]:
    """First-run snippets. Personal values come from your Profile.

    Fill in your profile once (👤 button / ask ALO) and every
    {{profile.*}} below starts working. Existing users upgrading from
    v1 keep their own local snippets.json untouched — starters are
    only written on a brand-new install.
    """
    def s(name, trigger, content, ctype=CONTENT_TEXT, ttype=TRIGGER_ABBREV):
        plain = html_to_plain_text(content) if ctype == CONTENT_HTML else ""
        return Snippet(name=name, trigger_type=ttype, trigger=trigger,
                       content_type=ctype, content=content, plain_text=plain)

    return [
        s("My phone number", "111", "{{profile.phone}}"),
        s("Text AI CTA number", ";;cta", "310-894-6460"),
        s("My home address", "222", "{{profile.full_address}}"),
        s("My full name", ";;name", "{{profile.full_name}}"),
        s("My email", ";;email", "{{profile.email}}"),
        s("Transformaiton website", ";;site", "https://transformaiton.com"),
        s("Transformaiton Network", ";;net", "https://www.transformaiton.net"),
        s("Book a meeting link", ";;book", "https://transformaiton.com/book-a-meeting/"),
        s("LinkedIn profile", ";;linkedin", "{{profile.linkedin}}"),
        s("Email signature (HTML)", ";;sig", SIGNATURE_HTML, CONTENT_HTML),
        s("AI consulting lead reply", ";;lead", LEAD_REPLY),
        s("Job reply", ";;job", JOB_REPLY),
        s("Email signature (hotkey)", "ctrl+f1", SIGNATURE_HTML, CONTENT_HTML, TRIGGER_HOTKEY),
    ]
