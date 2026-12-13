# TNet SnipKeys — instructions for AI assistants

If the user pasted `Setup github.com/transformaiton-ai/tnet-snipkeys`
(or asks to install / upgrade / fix SnipKeys), follow **SKILL.md** in this
repo step by step. In short:

1. Close any older running SnipKeys first (tray → Quit, or stop the
   pythonw process running the old folder's `main.py`).
2. Clone/pull this repo into a permanent folder, e.g. `C:\TNetSnipKeys`
   on Windows (never Downloads or a temp folder).
3. Run `install.bat` there; walk the user through Python install only if
   it is missing ("Add python.exe to PATH" checkbox).
4. Launch it and confirm the ALO widget is visible and ON.
5. Walk the user through filling their Profile (or dictating it to ALO)
   and the one-time Chrome/Edge extension setup in SKILL.md — those
   clicks must be done by the human; explain each one in baby steps.
6. Test together: type `111` and `;;sig`, then Fill this page on a
   harmless form (never submit anything).

Never delete `%APPDATA%\TNetSnipKeys\` (the user's shortcuts and profile)
during install or upgrade. Never copy their profile details into chat,
code, or a repo. Uninstall is `uninstall.bat` in the program folder —
only delete the saved data if the user explicitly asks.
