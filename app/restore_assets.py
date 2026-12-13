"""Restore binary assets (ALO art, icons, previews) from .b64 text twins.

The repo is pushed through a text-only channel, so every PNG/ICO also
ships as a base64 text file next to it (``alo-hello.png.b64``). On first
run / install this decodes any missing image back to the real file.
Idempotent and safe: existing files are left alone.
"""
from __future__ import annotations

import base64
import binascii
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSET_DIRS = (ROOT / "assets", ROOT / "extension" / "icons")


def restore_assets(root: Path = ROOT) -> list[str]:
    """Decode every ``*.b64`` under the asset dirs whose target is missing.

    Returns the repo-relative paths restored.
    """
    restored: list[str] = []
    for folder in (root / "assets", root / "extension" / "icons"):
        if not folder.is_dir():
            continue
        for encoded in sorted(folder.glob("*.b64")):
            target = encoded.with_suffix("")  # strip .b64 -> alo-hello.png
            if target.exists() and target.stat().st_size > 0:
                continue
            try:
                data = base64.b64decode(
                    "".join(encoded.read_text(encoding="ascii").split()),
                    validate=True,
                )
            except (OSError, ValueError, binascii.Error):
                continue
            tmp = target.with_suffix(target.suffix + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(target)
            restored.append(str(target.relative_to(root)))
    return restored


if __name__ == "__main__":
    done = restore_assets()
    print(f"Restored {len(done)} asset(s)." if done else "Assets already present.")
