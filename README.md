# TNet SnipKeys

**Type it. Paste it. Fill it.**

You type the same things all day — your phone, your address, your LinkedIn,
the same email replies. SnipKeys is a small always-on Windows widget with
**ALO**, your little robot assistant, living in it:

- **Shortcuts** — type `111` anywhere (Outlook, browser, Word) and it
  instantly becomes your phone number. `;;sig` pastes your formatted email
  signature. Hotkeys like `Ctrl+F1` paste without typing.
- **Profiles** — save who you are once (name, email, phone, LinkedIn,
  address, socials…). Keep several: *Personal*, *Job hunt*, …
- **👤 Fill this page** — applying for a job? One click and ALO scans the
  form and fills every field she knows from your profile: name, LinkedIn,
  email, address… only the empty ones, never passwords. She reports
  exactly what she filled and skipped.
- **🤖 Ask ALO** — tap ALO and just say it: “fill this page”, “my linkedin
  is …”, “add shortcut ;;thanks = Thank you!”, “what's missing in my
  profile”. Works offline, no API key.

## See it in action

| Fill this page | Shortcuts anywhere | A whole email from `aaa` |
|---|---|---|
| ![One click fills a job application](assets/gifs/01-fill-this-page.gif) | ![Type 11 for your phone, 22 for your address](assets/gifs/02-shortcuts-everywhere.gif) | ![One shortcut pastes a formatted email](assets/gifs/03-whole-email.gif) |
| **Hotkeys** | **Profiles** | **Ask ALO** |
| ![Ctrl+F1 pastes your signature](assets/gifs/04-hotkeys.gif) | ![Save who you are once, keep a few profiles](assets/gifs/05-profiles.gif) | ![Tell ALO and it saves, adds and checks](assets/gifs/06-ask-alo.gif) |

*Clips from the SnipKeys demo video. The shortcut codes, names and numbers in them are examples.*

![TNet SnipKeys main window](assets/preview-main.png)

A free tool from [transformaiton.net](https://www.transformaiton.net) —
more tools at [transformaiton.net/tools](https://www.transformaiton.net/tools).

## Install — one line, your AI does it

Open **Claude Code** (or Codex / Cursor / Gemini CLI) and paste:

```
Setup github.com/transformaiton-ai/tnet-snipkeys
```

Your AI clones this repo to a permanent folder (e.g. `C:\TNetSnipKeys`),
runs the installer, starts the widget, and walks you through the profile
and the one-time browser-extension clicks. No installer to download, no
account, no API key. (ChatGPT on the web can't install a repo this way —
use Claude Code or another coding assistant.)

Prefer doing it yourself? Clone/download this repo to `C:\TNetSnipKeys`
(not Downloads — it needs to stay there) and double-click
**`install.bat`**. It checks Python (and tells you how to get it if
missing), installs the packages into its own `.venv`, puts a
**TNet SnipKeys** shortcut on your desktop, and starts the widget.
3. **Fill in your profile** — click **Edit** on the 👤 Profile card, or tap
   ALO and tell her: “my first name is …”, “my linkedin is …”.
   Your profile is stored only on your computer
   (`%APPDATA%\TNetSnipKeys\profiles.json`) and is never uploaded.
4. Try it: open Notepad or Outlook and type `111`, then `;;sig`.
   Press **Ctrl+Alt+S** anywhere to show/hide the widget; closing it hides
   it to the system tray (near the clock) — it keeps listening.

> **Upgrading from v1?** Run the same setup line again — your AI closes
> the old version, replaces the program folder, and reinstalls. Your
> existing shortcuts in
> `%APPDATA%\TNetSnipKeys\snippets.json` are **not** touched — your `111`
> keeps pasting exactly what it pasted before. New installs get starter
> shortcuts that read from your profile (`{{profile.phone}}` etc.), so no
> personal data ever lives in the program code.

## Fill this page — one-time browser setup (30 seconds)

Honest bit: a desktop app cannot see inside a web page. So SnipKeys ships
a tiny **Chrome/Edge extension** (in the `extension/` folder) that does the
filling and talks **only** to the SnipKeys app on your own computer
(`127.0.0.1`). Your profile never goes to the internet.

1. In Chrome go to `chrome://extensions` (Edge: `edge://extensions`).
2. Turn ON **Developer mode** (top-right).
3. Click **Load unpacked** and choose the **`extension`** folder inside
   your SnipKeys folder. (The installer prints the exact path, and the app
   shows these steps too — just click **👤 Fill this page** before pairing.)
4. Open the extension's **Options** (its toolbar icon → Options, or
   Details → Extension options).
5. In SnipKeys click the **⚙ gear** (top-right) → **Copy** the pairing
   token → paste it into the extension options → **Save** →
   **Test connection** (should say “Connected”).
6. Click **Grant page access** → **Allow**. This lets the desktop app's
   Fill button work. (The extension's own popup button works without it,
   but a click in the desktop app is not a click on the extension, so
   Chrome asks for your explicit OK once. You can revoke it any time.)
7. Open any form — a job application is the perfect test — and click
   **👤 Fill this page** in SnipKeys, or the extension's own
   “Fill with my profile” button.

**What ALO fills:** she reads each field's label/autocomplete hints and
matches them to your profile — first/last/full name, email, phone,
LinkedIn, website/portfolio, company, job title, street address, city,
state, ZIP, country, X/Twitter, Instagram, Facebook, YouTube, GitHub.
She fills **only empty fields** (a Settings option can change that),
**never** passwords, hidden, file, checkbox or radio fields, highlights
what she filled in green, and reports back: *“Filled 6 fields · skipped 2
already filled · your profile has no value for: GitHub.”*

**Why the pairing token?** Without it, any website you visit could ask
`http://127.0.0.1:47821` for your profile from JavaScript. Every request
must carry the token, which only you and your extension know. Regenerate
it any time in Settings ⚙.

## Shortcuts

| You type / press | You get |
|---|---|
| `111` | your phone (from your profile) |
| `222` | your full home address (from your profile) |
| `;;name` / `;;email` | your full name / email |
| `;;linkedin` | your LinkedIn URL |
| `;;sig` or `Ctrl+F1` | your formatted HTML email signature |
| `;;lead` | AI-consulting lead reply (edit it to sound like you) |
| `;;job` | job reply |
| `;;site` / `;;net` / `;;book` | transformaiton.com / .net / booking link |
| `;;cta` | the public Text-AI number, 310-894-6460 |

- **Add:** the big round **+** at the bottom — or tell ALO:
  “add shortcut ;;thanks = Thank you so much!”
- **Edit:** double-click a row. **On/off:** click its ✔. **Delete:** the ×
  on the right of the row. **Pause everything:** the big ON/OFF switch.
- **Typed or hotkey:** each shortcut is either something you type
  (`;;sig`, `111`) or a hotkey (`Ctrl+F1`, `Alt+1`, `Ctrl+Shift+L`).
  Dangerous combos Windows relies on (`Ctrl+C`, `Ctrl+V`, `Alt+F4`…) are
  blocked with an explanation.
- **Profile variables:** put `{{profile.phone}}`, `{{profile.linkedin}}`,
  `{{profile.full_name}}`, `{{profile.full_address}}`… inside any
  shortcut and the active profile's value is pasted. If that profile field
  is still empty, SnipKeys **blocks the paste and tells you what's
  missing** instead of pasting a raw `{{...}}` into your email.
  Ask ALO “variables” for the full list.
- **Rich HTML:** snippets can paste with formatting (colors, bold, links)
  into Outlook/Gmail/Word, exactly like copying from a website. Best
  trick: select a formatted email you like, `Ctrl+C`, then in the editor
  click **📋 Capture from clipboard** — saved, formatting and all, no HTML
  writing. (Images survive only if they live on the web as URLs.)
- **Safety tip:** short triggers like `111` fire inside longer numbers
  too (typing `9111` triggers `111`). A prefix like `;;` or `zz` is safer
  for new shortcuts — but `111` works if you want it.

## Ask ALO

Tap ALO (top-left) and type like you'd talk:

- “fill this page” · “what's missing in my profile”
- “my linkedin is https://linkedin.com/in/you” (same for email, phone,
  city, company, job title, instagram…)
- “add shortcut ;;thanks = Thank you so much!”
- “list shortcuts” · “pause” · “resume” · “variables” · “help”

These built-in commands need **no API key and no internet**. If you want
free-form chat, Settings ⚙ can point ALO at an OpenAI-compatible endpoint
— a local [Ollama](http://localhost:11434) (`http://localhost:11434/v1`)
keeps everything on your computer. ⚠ A remote endpoint receives what you
type to ALO (your address/phone are never sent automatically), so only use
one you trust. With no endpoint configured, ALO says plainly which
commands she knows — she never fakes being an LLM.

## Settings ⚙, updates, help

The gear (top-right) holds: clipboard restore, always-on-top,
overwrite-filled-fields, start-with-Windows, show/hide hotkey,
**export/import backup** (shortcuts + profiles in one file — it contains
your profile, keep it private), the extension pairing token, and ALO's
optional brain.

The footer is the same as every TNet tool:
**transformaiton.net** · **UPDATE TO LATEST** (checks GitHub's
`version.json`, opens the download page if newer — your shortcuts and
profiles live outside the app folder and are never overwritten) ·
**HELP** → [transformaiton.net/tools/tnet-snipkeys](https://www.transformaiton.net/tools/tnet-snipkeys).

## Privacy, plainly

- Shortcuts and profiles live in `%APPDATA%\TNetSnipKeys\` on your
  computer. Nothing is uploaded, ever, by SnipKeys itself.
- The fill server listens on `127.0.0.1` only (your own machine), every
  request needs your pairing token, and CORS is granted only to browser
  extension origins — websites get nothing.
- The keyboard listener is how every text expander works; it only watches
  for your triggers. Your antivirus may ask about it — allow-list
  SnipKeys if it does.

## Troubleshooting

- **Shortcuts don't fire in some app:** if that app runs as Administrator,
  Windows blocks other programs from typing into it. Run SnipKeys as
  Administrator too, or use the app normally. Some fields block synthetic
  paste; the plain-text fallback still lands where formatting is stripped.
- **Fill says extension not connected:** is Chrome/Edge open, extension
  loaded, token pasted and saved? Settings ⚙ shows the connection status.
  Desktop Fill also needs **Grant page access** in the extension options.
- **Fill does nothing on a page:** browser-internal pages (`chrome://…`,
  the Web Store) can't be filled by any extension. Try a normal form.
- **Something broke on start:** run `run.bat` instead of the shortcut —
  it keeps a console open with the error. Re-running `install.bat` is
  always safe and never touches your data.
- **Port already in use:** another SnipKeys is probably running (check the
  tray). The fill server uses local port 47821.

## Uninstall

SnipKeys is a portable folder app, not a Windows-installed program, so it
does not appear in Settings → Apps and there is no Windows uninstall entry.
Double-click **`uninstall.bat`** in the SnipKeys folder instead: it closes
the app, removes the Desktop shortcut and the Start-with-Windows entry,
deletes the program folder, and asks whether to keep or delete your saved
shortcuts/profile in `%APPDATA%\TNetSnipKeys` (keep them if you are
upgrading). Remove the browser extension separately at
`chrome://extensions`. Upgrading does not require uninstalling — unzip the
new version over the old folder and run `install.bat` again; your data is
never touched.

## For developers

Python + tkinter (Windows), `keyboard` for the global hook, `pywin32` for
CF_HTML clipboard, `pystray` for the tray. The extension is Manifest V3
with a pure, Node-tested field matcher.

```
app/          gui · engine · profiles · fill_server · alo · update · storage
extension/    Chrome/Edge companion (load unpacked)
tests/        python -m unittest discover -s tests   ·   node --test tests/matcher.test.js
version.json  what UPDATE TO LATEST checks on GitHub
```

MIT licensed. Built by [Transformaiton](https://www.transformaiton.net) —
AI consulting & mentoring for small and medium businesses.
