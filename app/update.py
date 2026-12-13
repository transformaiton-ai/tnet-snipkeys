"""UPDATE TO LATEST — check GitHub for a newer SnipKeys.

Reads version.json from the public repo, compares semver, and if a
newer version exists the GUI opens the download page. Updating NEVER
touches user data: snippets/profiles live in %APPDATA%, not the app
folder, and nothing is overwritten automatically.
"""
from __future__ import annotations

import json
import re
import urllib.request

from . import __version__

REPO_URL = "https://github.com/transformaiton-ai/tnet-snipkeys"
VERSION_URL = ("https://raw.githubusercontent.com/transformaiton-ai/"
               "tnet-snipkeys/main/version.json")
DOWNLOAD_URL = REPO_URL + "/releases/latest"
HELP_URL = "https://www.transformaiton.net/tools/tnet-snipkeys"
SITE_URL = "https://www.transformaiton.net"


def parse_semver(text: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", str(text or ""))
    return tuple(int(p) for p in parts[:3]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    r, l = parse_semver(remote), parse_semver(local)
    width = max(len(r), len(l))
    return r + (0,) * (width - len(r)) > l + (0,) * (width - len(l))


def check_for_update(fetcher=None, local: str = __version__) -> dict:
    """Return {status: 'latest'|'newer'|'unreachable', remote, url, message}.

    fetcher(url) -> bytes is injectable for tests; default is urllib.
    """
    if fetcher is None:
        def fetcher(url: str) -> bytes:
            request = urllib.request.Request(
                url, headers={"User-Agent": "TNet-SnipKeys/" + __version__})
            with urllib.request.urlopen(request, timeout=8) as response:
                return response.read()
    try:
        data = json.loads(fetcher(VERSION_URL).decode("utf-8"))
        remote = str(data.get("version") or "")
        if not remote:
            raise ValueError("version.json has no version")
    except Exception:
        return {"status": "unreachable", "remote": "", "url": REPO_URL,
                "message": ("Couldn't check for updates right now (no internet, "
                            "or the GitHub page isn't up yet). You have "
                            f"v{local}.")}
    if is_newer(remote, local):
        return {"status": "newer", "remote": remote,
                "url": str(data.get("download_url") or DOWNLOAD_URL),
                "message": (f"A newer SnipKeys is out: v{remote} "
                            f"(you have v{local}). I'll open the download "
                            "page — your shortcuts and profiles stay safe, "
                            "they live outside the app folder.")}
    return {"status": "latest", "remote": remote, "url": REPO_URL,
            "message": f"You're on the latest SnipKeys (v{local}). ✔"}
