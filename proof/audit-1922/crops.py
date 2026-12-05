"""Crop the scan line(s) behind each audit finding at high resolution, for visual verification.

Renders the needed PDF pages with pdftoppm at 300 dpi, finds the finding's line through the IA
hOCR (fuzzy word match), crops one line above and below, and stacks the crops into labelled
montages crops/m01.png, m02.png ... with a list in crops/index.tsv.
"""
import csv, difflib, html, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SRC = Path(r"D:\bindery\sources\aeschylus_plays_g-m-cookson\1922-blackwell")
PDF = SRC / "fourplayssupplia00aescuoft.pdf"
SP = Path(r"C:\Users\executor\AppData\Local\Temp\claude\s\861553300101\scratchpad")
OUT = SP / "crops"; OUT.mkdir(exist_ok=True)
REND = OUT / "pages"; REND.mkdir(exist_ok=True)

hocr = (SRC / "fourplayssupplia00aescuoft_hocr.html").read_text(encoding="utf-8")
pages = {}
for pm in re.finditer(r"<div class=.ocr_page.[^>]*title=.bbox 0 0 (\d+) (\d+); ppageno (\d+)(.*?)(?=<div class=.ocr_page|\Z)", hocr, re.S):
    w, h, no, body = int(pm.group(1)), int(pm.group(2)), int(pm.group(3)), pm.group(4)
    lines = []
    for lm in re.finditer(r"class=.ocr_line.[^>]*title=.bbox (\d+) (\d+) (\d+) (\d+)[^>]*>(.*?)</span>\s*</span>", body, re.S):
        words = re.sub(r"<[^>]+>", " ", lm.group(5))
        lines.append((tuple(map(int, lm.group(1, 2, 3, 4))), html.unescape(" ".join(words.split()))))
    pages[no] = (w, h, lines)


def key(s):
    return re.sub(r"[^a-z ]", "", s.lower())


rows = [r for r in csv.reader(open(sys.argv[1], encoding="utf-8"), delimiter="\t") if r]
crops = []
for i, (label, page, needle) in enumerate(rows, 1):
    img_no = int(page) + 12
    png = REND / f"r-{img_no:03d}.png"
    if not png.exists():
        subprocess.run(["pdftoppm", "-r", "300", "-f", str(img_no), "-l", str(img_no), "-png", "-singlefile",
                        str(PDF), str(png.with_suffix(""))], check=True)
    im = Image.open(png)
    w, h, lines = pages[img_no]
    nw = set(w for w in key(needle).split() if len(w) > 2)
    def score(j):
        lw = set(w for w in key(lines[j][1]).split() if len(w) > 2)
        return (len(nw & lw), difflib.SequenceMatcher(None, key(lines[j][1]).replace(' ', ''), key(needle).replace(' ', '')).ratio())
    best = max(range(len(lines)), key=score)
    sx, sy = im.width / w, im.height / h
    y0 = lines[max(best - 1, 0)][0][1]; y1 = lines[min(best + 1, len(lines) - 1)][0][3]
    crop = im.crop((0, int(y0 * sy) - 8, im.width, int(y1 * sy) + 8))
    crops.append((f"{i:02d} {label} p.{page}: {needle[:60]}", crop)); print(i, score(best)[0], lines[best][1][:60])

font = ImageFont.truetype("arial.ttf", 22)
with open(OUT / "index.tsv", "w", encoding="utf-8") as idx:
    for m in range(0, len(crops), 6):
        part = crops[m:m + 6]
        W = max(c.width for _, c in part)
        H = sum(c.height + 34 for _, c in part)
        sheet = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(sheet); y = 0
        for lab, c in part:
            d.rectangle((0, y, W, y + 30), fill=(255, 235, 200)); d.text((6, y + 3), lab, fill="black", font=font)
            sheet.paste(c, (0, y + 32)); y += c.height + 34
        name = f"m{m // 6 + 1:02d}.png"
        sheet.save(OUT / name)
        for lab, _ in part:
            idx.write(f"{name}\t{lab}\n")
print(len(crops), "crops")
