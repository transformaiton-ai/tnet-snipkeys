---
name: tnet-snipkeys
description: "TNet SnipKeys v2, a Transformaiton Windows desktop tool with ALO the robot assistant. Shortcuts: typed abbreviations (111, ;;sig, ;;lead) and hotkeys (Ctrl+F1, Alt+1) paste plain text or rich HTML anywhere (Outlook, browser, Word); snippets can contain {{profile.*}} variables. Profiles: save name/email/phone/LinkedIn/address/socials once (multiple profiles, stored locally only), then 'Fill this page' scans a web form via the companion Chrome/Edge extension and fills empty fields from the active profile (never passwords). ALO chat understands plain commands offline (fill this page, my linkedin is ..., add shortcut ;;x = ..., what's missing). Use when the user wants to install SnipKeys on Windows, set up the browser extension/pairing, fill in a profile, add/edit shortcuts, or fix expanding/pasting/filling."
---

# TNet SnipKeys — install & help guide (for Claude Code / AI assistants)

You are helping a non-technical user on **Windows**. Do every step you can
yourself; ask the human only for the clicks a person must do (browser
extension loading, granting page access, typing their own profile details).
Explain in baby steps, one stage at a time, and confirm each stage worked
before moving on. Never ask for or store the user's password. Their
profile (address, phone…) stays on their computer — never copy it into
chat, code, or a repo.

## Install (one line for the user)

If the user pasted something like
`Setup github.com/transformaiton-ai/tnet-snipkeys`, do this:

1. Download/clone the repo to a permanent folder, e.g. `C:\TNetSnipKeys`
   (not Downloads, not a temp folder).
2. Run `install.bat` from that folder (or replicate it: `py -3 -m venv
   .venv`, `.venv\Scripts\python -m pip install -r requirements.txt`,
   desktop shortcut to `.venv\Scripts\pythonw.exe main.py`).
   If Python is missing, walk them through python.org and the
   **“Add python.exe to PATH”** checkbox, then re-run.
3. Launch it. Confirm with the user: the cream widget with ALO in the
   header is visible, the big switch says **ON / Listening**.
4. **Profile first:** ask them to click **Edit** on the 👤 Profile card and
   fill in at least first/last name, email, phone, LinkedIn — or tap ALO
   and dictate: “my first name is …”, “my linkedin is …”. Do NOT type
   their personal details for them from chat history.
5. Test shortcuts together: in Notepad/Outlook type `111` (their phone),
   `;;name`, `;;sig`. If a paste is blocked with “needs your profile”,
   that field is empty — fill it in the profile, don't edit the shortcut.
6. **Browser extension (human clicks required — walk them through):**
   - Chrome: `chrome://extensions` (Edge: `edge://extensions`) →
     **Developer mode ON** → **Load unpacked** → choose
     `C:\TNetSnipKeys\extension`.
   - Extension **Options** → in SnipKeys ⚙ gear → **Copy** pairing token →
     paste into options → **Save** → **Test connection** (expect
     “Connected”).
   - Click **Grant page access** → **Allow** (needed for the desktop
     Fill button; explain it can be revoked any time).
7. **Fill test:** open a harmless form (a job application page or a signup
   form — do not submit anything) and click **👤 Fill this page** in
   SnipKeys. Confirm ALO's report (“Filled N fields…”) and that filled
   fields are highlighted. If it says the extension is not connected,
   recheck step 6; if injection fails, page access wasn't granted.
8. Optional: Settings ⚙ → **Start with Windows** so it's always listening.

Upgrading / reinstalling (the user may already run an older SnipKeys):
FIRST close the running old version (tray → Quit, or stop the pythonw
process whose command line contains the old folder's `main.py`) — two
copies fight over the keyboard hook and local port 47821. Then replace
the program folder with a fresh clone of this repo and run `install.bat`
again. If the old copy lived in a different folder, delete that old folder
and its desktop shortcut after the new one starts (or run its
`uninstall.bat` and choose to KEEP the data). NEVER delete
`%APPDATA%\TNetSnipKeys\` on upgrade: `snippets.json` there is never
overwritten, existing shortcuts keep working exactly as before, and
profiles live in `profiles.json` beside it. Only run `uninstall.bat` with
data deletion if the user explicitly wants SnipKeys gone completely.

## How it works (so you can answer questions)

- **Shortcuts:** global keyboard hook; typed abbreviations erase themselves
  and paste via the clipboard; hotkeys paste directly. HTML snippets write
  CF_HTML + plain-text fallback, so formatting lands in Outlook/Word/
  browsers. **Capture from clipboard** in the editor saves a copied
  formatted email as a snippet.
- **Profile variables:** `{{profile.phone}}`, `{{profile.full_name}}`,
  `{{profile.linkedin}}`, `{{profile.full_address}}`, etc. inside any
  shortcut resolve from the active profile at paste time. Missing value →
  paste is blocked with a clear message (never a raw `{{...}}`).
- **Fill this page:** desktop apps can't read web pages, so the extension
  long-polls a localhost-only server (`127.0.0.1:47821`) in the app.
  Every request needs the pairing token header — that's what stops random
  websites from fetching the profile. The extension matches fields by
  autocomplete attributes first, then label/placeholder/name heuristics;
  fills only empty fields by default; never password/hidden/file/
  checkbox/radio; reports filled/skipped/no-value back to ALO.
- **ALO:** rule-based commands work offline with no key (“fill this page”,
  “what's missing”, “my email is …”, “add shortcut ;;x = …”, “pause”,
  “list shortcuts”, “variables”, “help”). An optional OpenAI-compatible
  endpoint (e.g. local Ollama `http://localhost:11434/v1`) can be set in
  Settings ⚙ for free-form chat — warn that a remote endpoint receives
  what they type to ALO.
- **UI map:** big ON/OFF switch = pause/resume all; ✔ on a row toggles it;
  double-click edits; × deletes; round **+** adds; ⚙ top-right =
  settings/import/export/token; footer = transformaiton.net ·
  UPDATE TO LATEST · HELP. Ctrl+Alt+S shows/hides; close = hide to tray.

## Troubleshooting

- **Nothing expands:** switch ON? Correct profile field filled (blocked
  pastes say what's missing)? Target app running as Administrator (run
  SnipKeys as Admin too, or don't elevate the target)? Antivirus blocking
  the keyboard hook (allow-list SnipKeys)? Run `run.bat` to see errors.
- **Fill not connected:** browser open? Extension loaded (developer mode
  stays on)? Token pasted + Saved + Test connection OK? Settings ⚙ shows
  status. Port 47821 busy = another SnipKeys already running (tray).
- **Fill clicks but nothing fills:** page access not granted (extension
  options), or it's a browser-internal page (`chrome://`, Web Store), or
  the form is inside an iframe/canvas the matcher can't see — ALO's report
  says what happened; the extension popup button is the fallback.
- **Wrong value pasted:** check which profile is active (switcher on the
  profile card) and whether the shortcut uses `{{profile.*}}` or old
  hard-coded text from v1.
- **Update:** UPDATE TO LATEST checks `version.json` on GitHub and opens
  the download page; user data in `%APPDATA%` is never overwritten.
  Re-running `install.bat` after unzipping a new version is the update.

## Privacy rules for you, the assistant

- Never put the user's phone/address/email into code, commits, issues, or
  chat summaries. Starters use `{{profile.*}}` on purpose.
- The pairing token and any ALO API key are local secrets — don't echo
  them back or commit them. Backup exports contain the profile; treat the
  file as private.
- Tests: `python -m unittest discover -s tests` and
  `node --test tests/matcher.test.js` (no Windows needed for logic tests).
