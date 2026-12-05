#!/usr/bin/env python3
"""Make docs/og-card.jpg (1200x630), the social-media preview card for the download page."""
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1200, 630
BG, INK, INK2, RULE = (246, 244, 238), (27, 27, 27), (90, 90, 86), (200, 196, 186)
FONTS = Path(r"C:\Windows\Fonts")


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


card = Image.new("RGB", (W, H), BG)
with zipfile.ZipFile(ROOT / "build" / "aeschylus-cookson.epub") as z:
    cover = Image.open(z.open("EPUB/images/cover.jpg")).convert("RGB")
ch = H - 90
cover = cover.resize((round(cover.width * ch / cover.height), ch), Image.LANCZOS)
card.paste(cover, (60, 45))
d = ImageDraw.Draw(card)
d.rectangle((60, 45, 60 + cover.width - 1, 45 + ch - 1), outline=RULE)

x = 60 + cover.width + 60
y = 120
for line in ("The Seven Plays", "of Aeschylus"):
    d.text((x, y), line, font=font("georgia.ttf", 64), fill=INK)
    y += 78
y += 14
d.text((x, y), "Rendered into English verse", font=font("georgiai.ttf", 34), fill=INK2)
y += 46
d.text((x, y), "by G. M. Cookson", font=font("georgiai.ttf", 34), fill=INK2)
y += 70
d.line((x, y, W - 70, y), fill=RULE, width=2)
y += 28
for line in ("All seven tragedies, from the first editions", "of 1922 and 1924. Free EPUB, Kobo, Kindle."):
    d.text((x, y), line, font=font("segoeui.ttf", 27), fill=INK2)
    y += 38
d.text((x, H - 95), "spinchange.com/aeschylus-cookson", font=font("segoeuib.ttf", 27), fill=(31, 111, 139))
card.save(ROOT / "docs" / "og-card.jpg", quality=88)
print("docs/og-card.jpg", card.size)
