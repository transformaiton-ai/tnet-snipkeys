"""ALO — the little robot who lives in SnipKeys.

Rule-based commands work with no API key and no internet. If the user
configures an OpenAI-compatible endpoint in Settings (e.g. a local
Ollama), free-form chat can go there instead — see ask_llm(). ALO never
pretends to be an LLM when none is configured; she lists what she knows.
"""
from __future__ import annotations

import json
import re
import urllib.request

from .profiles import FIELD_LABELS, Profile

# Words people use -> profile field key.
FIELD_ALIASES: dict[str, str] = {
    "first name": "first_name", "firstname": "first_name",
    "last name": "last_name", "lastname": "last_name", "surname": "last_name",
    "email": "email", "e-mail": "email", "mail": "email",
    "phone": "phone", "phone number": "phone", "mobile": "phone",
    "cell": "phone", "telephone": "phone",
    "linkedin": "linkedin", "linkedin profile": "linkedin",
    "linkedin url": "linkedin", "linkedin page": "linkedin",
    "website": "website", "site": "website", "portfolio": "website",
    "web site": "website", "homepage": "website",
    "company": "company", "employer": "company",
    "job title": "job_title", "title": "job_title", "job": "job_title",
    "role": "job_title", "position": "job_title",
    "street address": "street_address", "street": "street_address",
    "address": "street_address", "home address": "street_address",
    "address line 2": "address_line2", "apt": "address_line2",
    "apartment": "address_line2", "suite": "address_line2",
    "city": "city", "town": "city",
    "state": "state", "province": "state",
    "zip": "zip", "zip code": "zip", "postal code": "zip",
    "country": "country",
    "twitter": "twitter", "x": "twitter", "x profile": "twitter",
    "instagram": "instagram", "facebook": "facebook",
    "youtube": "youtube", "github": "github",
}

HELP_TEXT = (
    "Here's what I can do — just type it like you'd say it:\n"
    "• “fill this page” — fill the web form you're on from your profile\n"
    "• “what's missing in my profile”\n"
    "• “my linkedin is https://linkedin.com/in/you” (same for email, "
    "phone, city, company…)\n"
    "• “add shortcut ;;thanks = Thank you so much!”\n"
    "• “list shortcuts” · “pause” · “resume”\n"
    "• “variables” — the {{profile.*}} codes you can put in shortcuts"
)


def parse_command(text: str) -> dict:
    """Turn a chat line into an action dict the GUI executes.

    Actions: help, fill, missing, variables, list, pause, resume,
    set_field {key, value}, add_snippet {trigger, content}, unknown.
    Pure function — no side effects here.
    """
    raw = (text or "").strip()
    low = raw.lower().strip(" .! ")
    if not low:
        return {"action": "unknown", "text": raw}
    if low in ("help", "?", "hi", "hello", "hey", "alo", "what can you do"):
        return {"action": "help"}
    if re.search(r"\bfill\b.*\b(page|form|this)\b", low) or low in (
            "fill", "fill it", "autofill", "auto fill", "fill this page"):
        return {"action": "fill"}
    if "missing" in low or "what's empty" in low or "what is empty" in low \
            or "profile complete" in low or "check my profile" in low:
        return {"action": "missing"}
    if low in ("variables", "variable", "placeholders", "codes", "template variables"):
        return {"action": "variables"}
    if low in ("list shortcuts", "list", "show shortcuts", "my shortcuts",
               "shortcuts"):
        return {"action": "list"}
    if low in ("pause", "pause all", "stop", "turn off", "off"):
        return {"action": "pause"}
    if low in ("resume", "resume all", "start", "turn on", "on", "unpause"):
        return {"action": "resume"}

    # add shortcut ;;thanks = Thank you so much
    m = re.match(r"(?:add|create|new)\s+(?:a\s+)?shortcut\s+(\S+)\s*=\s*(.+)$",
                 raw, re.IGNORECASE | re.DOTALL)
    if m:
        return {"action": "add_snippet", "trigger": m.group(1).strip(),
                "content": m.group(2).strip()}
    m = re.match(r"shortcut\s+(\S+)\s*=\s*(.+)$", raw, re.IGNORECASE | re.DOTALL)
    if m:
        return {"action": "add_snippet", "trigger": m.group(1).strip(),
                "content": m.group(2).strip()}

    # my linkedin is X / set my email to X / phone: X
    m = re.match(r"(?:set\s+)?(?:my\s+)?(.+?)\s+(?:is|to|=|:)\s+(.+)$",
                 raw, re.IGNORECASE | re.DOTALL)
    if m:
        field_words = m.group(1).strip().lower()
        field_words = re.sub(r"^(the|my)\s+", "", field_words)
        key = FIELD_ALIASES.get(field_words)
        value = m.group(2).strip().strip(" .")
        if key and value:
            # URLs/numbers: keep exactly; names: keep as typed.
            return {"action": "set_field", "key": key, "value": value}

    return {"action": "unknown", "text": raw}


def missing_reply(profile: Profile) -> str:
    filled, total = profile.completeness()
    missing = profile.missing()
    if not missing:
        return (f"Your “{profile.name}” profile looks complete for the "
                f"important stuff ({filled}/{total} fields filled). "
                "Say “fill this page” on any form and I'll do the typing.")
    labels = ", ".join(FIELD_LABELS.get(k, k.replace("_", " ")) for k in missing)
    return (f"Your “{profile.name}” profile is {filled}/{total} filled. "
            f"Still missing: {labels}. Tell me like “my linkedin is …”, "
            "or open the 👤 profile editor.")


def variables_reply() -> str:
    lines = ["Put these in any shortcut and I'll swap in your profile:"]
    for key in ("full_name", "first_name", "last_name", "email", "phone",
                "linkedin", "website", "company", "job_title",
                "full_address", "city", "state", "zip", "country",
                "twitter", "instagram", "facebook", "youtube", "github"):
        lines.append("• {{profile." + key + "}}")
    return "\n".join(lines)


def unknown_reply() -> str:
    return ("Hmm, that one's beyond my little robot brain — I work offline "
            "with plain commands, no AI key needed.\n" + HELP_TEXT)


# --------------------------------------------------------------------------
# Optional brain: user-configured OpenAI-compatible endpoint (e.g. Ollama)
# --------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are ALO, the friendly robot assistant inside TNet SnipKeys, a "
    "desktop text-expander + profile form-filler by Transformaiton. "
    "Answer briefly and warmly. You can tell the user to type commands "
    "like 'fill this page', 'my linkedin is ...', 'add shortcut ;;x = ...'. "
    "Never invent the user's personal data."
)


def ask_llm(endpoint: str, model: str, api_key: str, user_text: str,
            profile_summary: str = "", timeout: float = 30.0) -> str:
    """One chat completion against an OpenAI-compatible /chat/completions.

    Raises RuntimeError with a human message on any failure — the GUI
    shows it and falls back to rule-based help.
    """
    base = (endpoint or "").strip().rstrip("/")
    if not base or not (model or "").strip():
        raise RuntimeError("No ALO brain configured (Settings ⚙).")
    url = base + "/chat/completions"
    system = SYSTEM_PROMPT
    if profile_summary:
        system += "\nUser profile summary: " + profile_summary
    payload = {"model": model.strip(),
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user_text}],
               "temperature": 0.6}
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json",
                 **({"Authorization": f"Bearer {api_key}"} if api_key else {})})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"ALO's brain didn't answer ({exc}). "
                           "Check the endpoint/model in Settings ⚙.") from exc
    try:
        return str(data["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("ALO's brain sent a reply I couldn't read.") from exc
