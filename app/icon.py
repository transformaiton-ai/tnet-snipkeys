"""Programmatic icon: blue rounded square, white key + 'S'. No external assets.

Run `python -m app.icon` to regenerate assets/icon.png and assets/icon.ico.
(v1 note: no ALO mascot in the icon yet — swap in brand art later if wanted.)
"""
from __future__ import annotations

from pathlib import Path

BLUE = (26, 86, 219, 255)       # Transformaiton blue
DARK = (13, 47, 120, 255)
WHITE = (255, 255, 255, 255)
CREAM = (255, 248, 235, 255)


def make_icon(size: int = 256):
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = size // 16
    d.rounded_rectangle([pad, pad, size - pad, size - pad],
                        radius=size // 5, fill=BLUE, outline=DARK, width=max(2, size // 64))
    # Key ring (top-left) + shaft to bottom-right: a "shortcut key".
    r = size // 6
    cx, cy = size // 3, size // 3
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CREAM, width=max(3, size // 28))
    w = max(3, size // 28)
    d.line([cx + r // 2, cy + r // 2, size * 3 // 4, size * 3 // 4], fill=CREAM, width=w)
    d.line([size * 5 // 8, size * 5 // 8, size * 5 // 8 + size // 10, size * 5 // 8],
           fill=CREAM, width=w)
    d.line([size * 3 // 4, size * 3 // 4, size * 3 // 4, size * 3 // 4 - size // 10],
           fill=CREAM, width=w)
    # Bold S, bottom-left.
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", size // 3)
    except Exception:
        font = ImageFont.load_default()
    d.text((size // 9, size * 9 // 16), "S", font=font, fill=WHITE)
    return img


def save_assets() -> list[Path]:
    assets = Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    img = make_icon(256)
    png = assets / "icon.png"
    ico = assets / "icon.ico"
    img.save(png)
    img.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return [png, ico]


if __name__ == "__main__":
    for p in save_assets():
        print(p)
