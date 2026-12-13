# TNet SnipKeys Fill — browser extension

Companion extension for the **TNet SnipKeys** desktop app (v2 Profiles).
It fills web forms from your SnipKeys profile — name, email, phone,
address, company, social links — in one click:

- **From the desktop app:** click **“Fill this page”** in SnipKeys and the
  active browser tab's form is filled.
- **From the browser:** click the extension icon, then
  **“👤 Fill with my profile”**.

Filled fields get a brief green outline, and a small toast in the corner
of the page says how many fields were filled. Fields that already have a
value are left alone (unless the app sends an overwrite fill), and
password, hidden, file, checkbox and radio fields are **never** touched.

## Install (load unpacked)

The extension is not in the Chrome Web Store; you load it from this
folder once, and it stays installed.

### Chrome

1. Open `chrome://extensions` in Chrome.
2. Turn on **Developer mode** (switch in the top-right corner).
3. Click **Load unpacked**.
4. Choose this `extension` folder (the one containing `manifest.json`).
5. Optional: click the puzzle-piece icon in the toolbar and pin
   **TNet SnipKeys Fill** so its button is always visible.

### Edge

1. Open `edge://extensions` in Edge.
2. Turn on **Developer mode** (switch in the left sidebar).
3. Click **Load unpacked**.
4. Choose this `extension` folder (the one containing `manifest.json`).
5. Optional: pin **TNet SnipKeys Fill** to the toolbar.

> After updating the extension files, go back to `chrome://extensions`
> (or `edge://extensions`) and click the **↻ Reload** button on the
> SnipKeys card.

## Pair with the desktop app (once)

1. Open the **TNet SnipKeys** desktop app on this computer.
2. Open your **Profile** (the browser-fill / Profiles section) and copy
   the **pairing token**.
3. Click the extension icon → **Pairing / Options**
   (or right-click the icon → **Options**).
4. Paste the token. Leave the port at **47821** unless you changed it in
   the app.
5. Click **Save**, then **Test connection**. You should see
   “Connected to TNet SnipKeys”.

The popup's status line also shows whether the app is reachable.

## Privacy

- The extension talks **only** to `http://127.0.0.1` — your own computer —
  where the SnipKeys desktop app listens. It has no other network access
  and loads no external resources, fonts, or analytics.
- Every request to the app carries your pairing token
  (`X-SnipKeys-Token`), so other programs/websites on your computer
  cannot ask the app for your profile or trigger a fill.
- Your profile never leaves your computer. It goes from the desktop app
  straight into the form fields on the page you asked to fill — the same
  as if you had typed it yourself.
- The token is stored only in the browser's local extension storage.
- The extension only reads/fills a page when you ask it to (the app's
  “Fill this page”, or the popup's Fill button). It does not run on pages
  in the background, and it never fills password fields.

## Troubleshooting

**Popup says “Not paired yet”**
Open **Pairing / Options**, paste the token from the desktop app, Save.

**Popup says “SnipKeys app not reachable”**
The desktop app must be running on this computer. Start SnipKeys, check
the port in Options matches the app (default 47821), then click
**Test connection** in Options. If the app is running but the test still
fails, re-copy the token — a truncated paste is the usual cause (the app
rejects a wrong token).

**“Fill this page” in the app does nothing**
Make sure the browser window with the form is the active window and the
form tab is the selected tab, then try again. The extension fills the
*active* tab only.

**“SnipKeys can only fill http/https pages”**
Browser-internal pages (`chrome://…`, `edge://…`, the New Tab page,
extension pages, PDF viewer) cannot be filled by any extension. Open the
real web form first.

**Some fields were skipped**
That is by design: fields that already contain a value are not
overwritten, dropdowns are skipped when no option matches your profile
value (e.g. your state is not in the list), and fields with no value in
your profile are reported as such in the popup summary. Fill in the
missing profile values in the desktop app and try again.

**A field got the wrong value, or was not recognised**
The extension matches fields by their `autocomplete` attribute first,
then by label/placeholder/name (e.g. “LinkedIn URL”, “Company email”).
Oddly-labelled fields can miss. Nothing is submitted for you — always
glance over the form before sending it.

**The extension disappeared after a browser update / profile change**
Load it unpacked again (steps above) and re-paste the pairing token.


## Why "Grant page access"?

Clicking the extension's own popup button grants temporary access to that
tab (`activeTab`). But the desktop app's **Fill this page** button is not a
click on the extension, so Chrome needs your explicit permission to let the
extension fill pages on the app's request. That is why page access is an
*optional* permission you grant once in the options page — it is not
demanded at install, and you can revoke it any time in
`chrome://extensions` → Details → Site access.
