#!/usr/bin/env python3
"""TNet SnipKeys — type it, paste it, fill it. Windows desktop tool.

Run:  python main.py        (or double-click run.bat / the desktop shortcut)
Data: %APPDATA%\\TNetSnipKeys\\snippets.json + profiles.json (never here)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.restore_assets import restore_assets  # noqa: E402

restore_assets()  # decode ALO art/icons from .b64 twins on first run

from app.gui import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
