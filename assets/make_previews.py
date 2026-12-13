"""Generate README preview images (faithful mock renders of the v2 UI).

Run:  python assets/make_previews.py
Uses the real brand ALO art from assets/. These are previews composed
with Pillow — the live window is tkinter (see app/gui.py); a real
screen recording/GIF comes from a Windows run.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent
CREAM, INK, SOFT = "#FFF6EA", "#1E1B3A", "#4A4665"
CORAL, CYAN, BLUE, PEACH, DIVIDER, GREEN = (
    "#FF5A36", "#8FE3F2", "#2F6BF0", "#FFE3D6", "#D9CDBB", "#1F9D55")
W, H = 840, 1180


def font(size, bold=False):
    names = (["DejaVuSans-Bold.ttf"] if bold else ["DejaVuSans.ttf"])
    for base in ("/usr/share/fonts/truetype/dejavu/", "C:/Windows/Fonts/"):
        for name in names + (["arialbd.ttf"] if bold else ["arial.ttf"]):
            try:
                return ImageFont.truetype(base + name, size)
            except OSError:
                continue
    return ImageFont.load_default()


def paste_alo(img, name, width, xy):
    alo = Image.open(ASSETS / name).convert("RGBA")
    alo = alo.resize((width, round(alo.height * width / alo.width)),
                     Image.LANCZOS)
    img.paste(alo, xy, alo)
    return alo.height


def header(d, img):
    d.rectangle([0, 0, W, 150], fill=INK)
    paste_alo(img, "alo-hello.png", 105, (24, 16))
    d.text((150, 34), "TNet SnipKeys", font=font(46, True), fill="white")
    d.text((152, 92), "Type it. Paste it. Fill it. — tap ALO to chat",
           font=font(24), fill=CYAN)
    d.text((W - 70, 44), "⚙", font=font(48), fill="white")


def footer(d, status):
    d.rectangle([0, H - 118, W, H - 64], fill=PEACH)
    d.text((22, H - 102), status, font=font(23), fill=INK)
    d.rectangle([0, H - 64, W, H], fill=INK)
    d.text((22, H - 46), "transformaiton.net", font=font(26), fill=CYAN)
    d.text((W // 2 - 128, H - 46), "UPDATE TO LATEST", font=font(26, True),
           fill="white")
    d.text((W - 100, H - 46), "HELP", font=font(26, True), fill="white")


def card(d, box):
    d.rounded_rectangle(box, 18, fill="white", outline=DIVIDER, width=2)


def toggle_on(d, x, y):
    d.rounded_rectangle([x, y, x + 132, y + 62], 31, fill=GREEN)
    d.text((x + 18, y + 16), "ON", font=font(26, True), fill="white")
    d.ellipse([x + 72, y + 5, x + 124, y + 57], fill="white", outline=INK, width=2)
    d.text((x + 152, y + 12), "Listening", font=font(34, True), fill=GREEN)
    d.text((W - 330, y + 18), "Ctrl+Alt+S = show/hide", font=font(23), fill=SOFT)


def main_window():
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    header(d, img)
    toggle_on(d, 28, 178)
    card(d, [28, 268, W - 28, 492])
    d.text((52, 288), "Profile", font=font(30, True), fill=INK)
    d.rounded_rectangle([250, 284, 560, 332], 8, outline=DIVIDER, width=2)
    d.text((268, 294), "Personal", font=font(26), fill=INK)
    d.text((528, 294), "▾", font=font(26), fill=SOFT)
    d.rounded_rectangle([W - 168, 284, W - 52, 332], 8, outline=DIVIDER, width=2)
    d.text((W - 140, 294), "Edit", font=font(26), fill=INK)
    d.text((52, 348), "Your Name · 14/19 fields filled · ready to fill forms ✔",
           font=font(23), fill=SOFT)
    d.rounded_rectangle([52, 392, W - 52, 468], 12, fill=CORAL)
    d.text((W // 2 - 128, 410), "Fill this page", font=font(32, True), fill=INK)
    d.text((28, 512), "Your shortcuts — click ✔ on/off · double-click to edit",
           font=font(23), fill=SOFT)
    rows = [("111", "My phone number", "Text", True),
            ("222", "My home address", "Text", True),
            (";;linkedin", "LinkedIn profile", "Text", True),
            (";;sig", "Email signature (HTML)", "HTML", True),
            (";;lead", "AI consulting lead reply", "Text", True),
            ("ctrl+f1", "Email signature (hotkey)", "HTML ⌨", False)]
    y = 548
    for trigger, name, kind, on in rows:
        card(d, [28, y, W - 28, y + 62])
        d.text((48, y + 12), "✔" if on else "○", font=font(34, True),
               fill=GREEN if on else "#B9B3A4")
        tw = 34 + len(trigger) * 17
        d.rounded_rectangle([104, y + 12, 104 + tw, y + 50], 8,
                            fill=CYAN if on else "#EDE7DA")
        d.text((118, y + 16), trigger, font=font(25, True), fill=INK)
        d.text((130 + tw, y + 16), name, font=font(26),
               fill=INK if on else SOFT)
        d.text((W - 190, y + 18), kind, font=font(23), fill=SOFT)
        d.text((W - 78, y + 8), "×", font=font(40, True), fill="#C0392B")
        y += 70
    d.ellipse([W // 2 - 44, y + 6, W // 2 + 44, y + 94], fill=CORAL,
              outline=INK, width=3)
    d.text((W // 2 - 16, y + 18), "+", font=font(58, True), fill=INK)
    footer(d, "Listening… type a shortcut anywhere, or press its hotkey.")
    img.save(ASSETS / "preview-main.png")


def alo_chat():
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    header(d, img)
    paste_alo(img, "alo-typing.png", 150, (28, 168))
    d.text((200, 196), "ALO", font=font(44, True), fill=INK)
    d.text((202, 252), "Your SnipKeys robot. Ask me to fill, fix or add.",
           font=font(24), fill=SOFT)
    card(d, [28, 330, W - 28, 880])
    d.rounded_rectangle([52, 356, 640, 520], 16, fill="#EAF2FF")
    d.text((76, 374), "ALO", font=font(22, True), fill=BLUE)
    for i, line in enumerate(["Hi! Your “Personal” profile still",
                              "needs: LinkedIn. Tell me here —",
                              "like “my linkedin is …”"]):
        d.text((76, 408 + i * 34), line, font=font(27), fill=INK)
    d.rounded_rectangle([330, 548, W - 52, 640], 16, fill=PEACH)
    d.text((356, 566), "You", font=font(22, True), fill=BLUE)
    d.text((356, 596), "my linkedin is linkedin.com/in/you",
           font=font(25), fill=INK)
    d.rounded_rectangle([52, 668, 680, 856], 16, fill="#EAF2FF")
    d.text((76, 686), "ALO", font=font(22, True), fill=BLUE)
    for i, line in enumerate(["Saved ✔ Now open any form and",
                              "say “fill this page” — I'll do",
                              "the typing for you."]):
        d.text((76, 720 + i * 34), line, font=font(27), fill=INK)
    d.rounded_rectangle([28, 908, W - 190, 976], 10, fill="white",
                        outline=DIVIDER, width=2)
    d.text((48, 926), "fill this page", font=font(27), fill=SOFT)
    d.rounded_rectangle([W - 170, 908, W - 28, 976], 10, fill=BLUE)
    d.text((W - 132, 924), "Send", font=font(28, True), fill="white")
    footer(d, "ALO works offline — no API key needed for commands.")
    img.save(ASSETS / "preview-alo.png")


def profile_editor():
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 110], fill=INK)
    d.text((28, 28), "My Profile", font=font(42, True), fill="white")
    d.text((W - 330, 40), "Personal  ▾", font=font(28), fill=CYAN)
    fields = [("About you", None), ("First name", "Your"), ("Last name", "Name"),
              ("Email", "you@example.com"), ("Phone", "555-0100"),
              ("Links", None), ("LinkedIn profile URL", "linkedin.com/in/you"),
              ("Website / portfolio", "your-site.com"),
              ("Work", None), ("Company", "Your Company"),
              ("Job title", "Founder"),
              ("Home address", None), ("Street address", "1 Main St"),
              ("City", "Your City"), ("State / ZIP", "CA · 90001")]
    y = 140
    for label, value in fields:
        if value is None:
            d.text((28, y + 8), label, font=font(28, True), fill=BLUE)
            y += 52
            continue
        d.text((28, y + 12), label, font=font(25), fill=INK)
        d.rounded_rectangle([340, y, W - 28, y + 52], 8, fill="white",
                            outline=DIVIDER, width=2)
        d.text((358, y + 12), value, font=font(25), fill=INK)
        y += 64
    d.text((28, y + 6), "Everything stays on this computer — never uploaded.",
           font=font(23), fill=SOFT)
    d.rounded_rectangle([W - 300, y + 52, W - 28, y + 124], 12, fill=BLUE)
    d.text((W - 252, y + 70), "Save profile", font=font(28, True), fill="white")
    img.save(ASSETS / "preview-profile.png")


def fill_result():
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    header(d, img)
    d.text((28, 180), "Applying for a job? One click:", font=font(36, True),
           fill=INK)
    card(d, [28, 240, W - 28, 760])
    d.text((52, 262), "Job application", font=font(30, True), fill=INK)
    rows = [("First name", "Your", True), ("Last name", "Name", True),
            ("Email", "you@example.com", True),
            ("LinkedIn", "linkedin.com/in/you", True),
            ("Phone", "(already filled — skipped)", False),
            ("Password", "••••••••  (never touched)", False)]
    y = 322
    for label, value, filled in rows:
        d.text((52, y + 10), label, font=font(25), fill=SOFT)
        d.rounded_rectangle([280, y, W - 52, y + 54], 8, fill="white",
                            outline=GREEN if filled else DIVIDER,
                            width=4 if filled else 2)
        d.text((298, y + 12), value, font=font(25), fill=INK)
        y += 70
    d.rounded_rectangle([W - 452, 700, W - 52, 764], 14, fill=INK)
    d.text((W - 428, 716), "SnipKeys filled 4 fields ✔",
           font=font(26, True), fill="white")
    d.rounded_rectangle([52, 800, W - 52, 880], 12, fill=CORAL)
    d.text((W // 2 - 128, 820), "Fill this page", font=font(32, True),
           fill=INK)
    d.text((28, 912), "ALO: Filled 4 fields · skipped 1 already filled ·",
           font=font(25), fill=INK)
    d.text((28, 948), "passwords are never touched.", font=font(25), fill=INK)
    footer(d, "Filled 4 fields (First name, Last name, Email, LinkedIn).")
    img.save(ASSETS / "preview-fill.png")


if __name__ == "__main__":
    main_window()
    alo_chat()
    profile_editor()
    fill_result()
    print("previews written to", ASSETS)
