#!/usr/bin/env python
"""Convert the 1924 Chapman & Hall PDF (Google OCR text layer) to CONVENTIONS markup.

Run:  python -I tools/pdf_convert.py
Writes raw/00-front-1924.txt, raw/05-agamemnon.txt, raw/06-choephoroe.txt,
raw/07-eumenides.txt, raw/convert-notes-1924.tsv, and the source-side
pagemap.tsv (pdf page -> printed page).

Uses PyMuPDF for the text layer (line boxes) and for measuring the length
of dash glyphs on the page image (hyphen vs em dash).
"""
import re
import statistics
import sys
import warnings
from collections import Counter

warnings.filterwarnings("ignore")
import fitz  # PyMuPDF
import numpy as np

SRC = r"D:\bindery\sources\aeschylus_plays_g-m-cookson\1924-chapman-hall"
PDF = SRC + r"\uiug.30112045941868.pdf"
OUT = r"D:\bindery\private\aeschylus_plays_g-m-cookson\raw"
PAGE_OFFSET = 9          # printed = pdf - 9 (verified against the OCR page numbers)
EM = 11.0                # pt per em in the page space of this PDF (355 pt wide pages)
ZOOM = 4

PLAYS = [
    dict(file="05-agamemnon.txt", title="AGAMEMNON", first=12, last=79,
         abbr={"Cho": "CHORUS", "Ca": "CASSANDRA", "Clyt": "CLYTAEMNESTRA", "Her": "HERALD",
               "Ag": "AGAMEMNON", "Aeg": "AEGISTHUS", "Chorus Leader": "CHORUS LEADER"}),
    dict(file="06-choephoroe.txt", title="CHOEPHOROE", first=82, last=125,
         abbr={"Or": "ORESTES", "Cho": "CHORUS", "El": "ELECTRA", "Clyt": "CLYTAEMNESTRA",
               "Nurse": "NURSE", "All": "ALL", "Aeg": "AEGISTHUS", "Doorkeeper": "DOORKEEPER",
               "Pyl": "PYLADES"}),
    dict(file="07-eumenides.txt", title="EUMENIDES", first=128, last=169,
         abbr={"Cho": "CHORUS", "Ath": "ATHENA", "Ap": "APOLLO", "Or": "ORESTES",
               "Ghost": "GHOST OF CLYTAEMNESTRA", "Chorus Leader": "CHORUS LEADER", "A Fury (still asleep)": "A FURY (still asleep)"}),
]
# scene lines as printed (matched at row start after normalisation)
SCENE_RE = re.compile(r"^(Argos ?:|Delphi\.|Scene\.|The Inner Court|Before the Palace\.)")
DIR_RE = re.compile(
    r"^(\[|\(To |\(Aside|Exit\b|Exeunt\b|Enter\b|Re-?enter\b|They (withdraw|enter)\b|"
    r"She (enters|rushes|moves)\b|He (turns|crouches|descends|rushes|goes|falls)\b|"
    r"The (Beacon|Temple|Chorus|Nurse|Doors?|Ghost|Furies|Inner|scene)\b|"
    r"A (noise|pause|year|silence)\b|Whining|Growling|Two sharp|Orestes and Pylades\.|"
    r"Clytæmnestra follows|Clytaemnestra follows|Electra, Orestes and Pylades|"
    r"Orestes drags|The scene discovers|The Chorus|Pylades|Apollo retires|A shriek is heard|"
    r"The Judges cast)")
CHAR_VERB_RE = re.compile(
    r"^(Agamemnon|Clytæmnestra|Clytaemnestra|Cassandra|Aegisthus|Orestes|Pylades|Electra|Apollo|Athena|"
    r"Chorus|Herald|Watchman|Nurse)( and [A-ZÆ][\wæ]+)? (comes|come|enter|enters|goes|exit|leaves|follows|"
    r"retires|withdraws|rushes|kneels|embraces|returns|drags)\b")
DIR_VERB_RE = re.compile(
    r"^([A-ZÆ][\wæ]+( and [A-ZÆ][\wæ]+)?|The [A-Z][\w]+|He|She|They)( [\wæ]+)* "
    r"(comes|come|enter|enters|goes|exit|exits|leaves|follows|descends|turns|rushes|moves|retires|"
    r"opens|withdraw|withdraws|falls|kneels|embraces|kisses|points|sinks|starts|returns)\b")
ELIDE = {"tis", "twas", "twere", "twill", "twould", "twixt", "gainst", "neath", "tween",
         "bout", "mid", "twill", "twas", "twill", "thas", "scape", "tis"}
GREEK = str.maketrans({"Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K",
                       "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
                       "ο": "o", "ν": "v", "С": "C", "О": "O", "Р": "P"})

flagged_conv = Counter()
notes = []          # (play, pdf, printed, line, kind, text)


def note(play, pdf, printed, kind, text):
    notes.append((play, pdf, printed, kind, text))


# ---------------------------------------------------------------- page reading
doc = fitz.open(PDF)


def measure_dash(dark, cx_pt, y0, y1):
    """Longest thin horizontal dark run through x=cx_pt within the dash box (pt)."""
    cx = int(cx_pt * ZOOM)
    best = 0.0
    for y in range(int((y0 + (y1 - y0) * 0.25) * ZOOM), int(y1 * ZOOM)):
        if y < 12 or y >= dark.shape[0] - 12 or cx <= 0 or cx >= dark.shape[1] - 1:
            continue
        if not dark[y, cx]:
            continue
        l = cx
        while l > 0 and dark[y, l - 1]:
            l -= 1
        r = cx
        while r < dark.shape[1] - 1 and dark[y, r + 1]:
            r += 1
        h = int(dark[y - 12:y + 13, cx].sum())
        if h <= 10:
            best = max(best, (r - l + 1) / ZOOM)
    return best


def read_page(pn):
    """Return dict(top=text or None, bottom=list of texts, segs=[(x0,y0,x1,y1,text)])"""
    p = doc[pn - 1]
    pix = p.get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM), colorspace=fitz.csGRAY)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    dark = a < 140
    segs = []
    ambiguous = []
    for b in p.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            runs = []          # a tall OCR line can merge two printed lines: split it by span height
            cur = None
            for s in l["spans"]:
                x0, y0, x1, y1 = s["bbox"]
                yc = (y0 + y1) / 2
                if cur is not None and abs(yc - statistics.mean(cur["ys"])) > 5.5:
                    runs.append(cur)
                    cur = None
                if cur is None:
                    cur = dict(parts=[], prev_x1=None, prev_t="", ys=[], box=[x0, y0, x1, y1])
                t = s["text"]
                if t == "-":
                    m = measure_dash(dark, (x0 + x1) / 2, y0, y1)
                    if m >= 8.5:
                        t = "—"
                    elif m >= 5.0:
                        ambiguous.append((round(m, 1), l["bbox"][1]))
                elif len(t) > 1 and t.endswith("-"):
                    m = measure_dash(dark, x1 - 1.5, y0, y1)
                    if m >= 8.5:
                        t = t[:-1] + "—"
                    elif m >= 5.0:
                        ambiguous.append((round(m, 1), l["bbox"][1]))
                if cur["prev_x1"] is not None and cur["prev_t"][-1:].isalnum() and t[:1].isalnum():
                    cur["parts"].append(" ")
                cur["parts"].append(t)
                cur["prev_x1"] = x1
                cur["prev_t"] = t
                cur["ys"].append(yc)
                bx = cur["box"]
                cur["box"] = [min(bx[0], x0), min(bx[1], y0), max(bx[2], x1), max(bx[3], y1)]
            if cur is not None:
                runs.append(cur)
            for rn in runs:
                text = "".join(rn["parts"])
                if re.fullmatch(r"\d{1,3}", text.strip()) and (rn["box"][3] - rn["box"][1]) < 5                         and rn["box"][1] > 80:
                    continue            # a speck read as a number inside the text block
                if text.strip():
                    segs.append(tuple(rn["box"]) + (text,))
    return dict(segs=segs, ambiguous=ambiguous)


# ---------------------------------------------------------------- text cleanup
def fix_quotes(t):
    dopen = False
    out = []
    n = len(t)
    i = 0
    while i < n:
        ch = t[i]
        prev = t[i - 1] if i > 0 else " "
        nxt = t[i + 1] if i + 1 < n else " "
        if ch in '"“”':
            if i == 0:
                is_open = True
            elif prev.isspace():
                is_open = not nxt.isspace() and nxt not in ",.;:!?)"
                if nxt.isspace():
                    # spaced on both sides: closing if one is already open on this row, or at the very end
                    is_open = (not dopen) and bool(t[i + 1:].strip())
            else:
                is_open = prev in "([—‘“" and nxt not in ",.;:!?"
            dopen = is_open
            if is_open:
                out.append("“")
                j = i + 1
                while j < n and t[j] == " ":
                    j += 1
                i = j
                continue
            else:
                while out and out[-1] == " ":
                    out.pop()
                out.append("”")
                i += 1
                continue
        if ch in "'‘’":
            if i == 0 or prev.isspace() or prev in "([—“":
                # look at following word
                m = re.match(r"\s*([A-Za-z]+)", t[i + 1:])
                word = m.group(1).lower() if m else ""
                if nxt in ",.;:!?)—-" or (nxt.isspace() and not word):
                    while out and out[-1] == " ":
                        out.pop()
                    out.append("’")
                    i += 1
                    continue
                if word in ELIDE:
                    out.append("’")
                    j = i + 1
                    while j < n and t[j] == " ":
                        j += 1
                    i = j
                    continue
                out.append("‘")
                j = i + 1
                while j < n and t[j] == " ":
                    j += 1
                i = j
                continue
            else:
                out.append("’")
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def strip_noise(t):
    return "".join(ch for ch in t if ord(ch) < 0x250 or ch in "—’‘“”…")


def clean(t):
    t = t.translate(GREEK)
    t = strip_noise(t)
    t = t.replace("\u00a0", " ")
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"(?<=[)!?;:,])\s*-(?=[A-Za-z“‘\"'])", "—", t)   # a hyphen never follows these: it is a dash
    t = re.sub(r"\s*—\s*", "—", t)
    t = re.sub(r"\s+([;:?!,.)])", r"\1", t)
    t = re.sub(r"\(\s+", "(", t)
    t = fix_quotes(t)
    t = re.sub(r"\s+([;:?!,.)])", r"\1", t)
    return t.strip()


# ---------------------------------------------------------------- row building
class Row:
    __slots__ = ("segs", "x0", "x1", "y", "text", "label", "body_x0", "kind", "indent",
                 "pdf", "gap", "stray", "glued")

    def __repr__(self):
        return f"<{self.kind} {self.x0:.0f} {self.y:.0f} {self.label!r} {self.text!r}>"


def build_rows(pn):
    pg = read_page(pn)
    segs = sorted(pg["segs"], key=lambda s: ((s[1] + s[3]) / 2, s[0]))
    top_txt = None
    bottom = []
    keep = []
    for s in segs:
        x0, y0, x1, y1, t = s
        tt = t.strip()
        yc = (y0 + y1) / 2
        if yc < 62 and re.fullmatch(r"[0-9IOlLi!]{1,4}", tt) and 130 < (x0 + x1) / 2 < 240:
            top_txt = tt
            continue
        if yc > 430 and (re.fullmatch(r"[0-9IOl]{1,4}", tt) or re.fullmatch(r"[A-Z]", tt)):
            bottom.append(tt)
            continue
        if tt in ("LIBRARY", "UNIVERSITY OF ILLINOIS", "REMOTE STORAGE"):
            continue
        keep.append(s)
    rows = []
    for s in sorted(keep, key=lambda s: (s[1] + s[3]) / 2):
        yc = (s[1] + s[3]) / 2
        if rows and abs(rows[-1]["y"] - yc) < 4.5:
            rows[-1]["segs"].append(s)
            rows[-1]["y"] = statistics.mean(((q[1] + q[3]) / 2) for q in rows[-1]["segs"])
        else:
            rows.append(dict(y=yc, segs=[s]))
    out = []
    for r in rows:
        ss = sorted(r["segs"], key=lambda s: s[0])
        row = Row()
        row.segs = ss
        row.x0 = ss[0][0]
        row.x1 = max(s[2] for s in ss)
        row.y = r["y"]
        row.pdf = pn
        row.label = None
        row.stray = False
        row.glued = False
        out.append(row)
    return out, top_txt, bottom, pg["ambiguous"]


LABEL_SEG = re.compile(r"^\s*([A-Z][a-z]{0,9}( Leader)?|A Fury \(still asleep\)|A Fury|\d{1,2}|I)\s?\.\s*$")
NUM_LABEL_SEG = re.compile(r"^\s*(\d{1,2}|I)\s*$")
NONLABEL = {"Exit", "Exeunt", "Delphi", "Scene", "Enter"}


def classify_rows(rows, play, plays_names):
    abbr = play["abbr"]
    for row in rows:
        first = row.segs[0][4]
        m = LABEL_SEG.match(first)
        if not m and len(row.segs) > 1 and NUM_LABEL_SEG.match(first) and                 row.segs[1][0] - row.segs[0][2] >= 8:
            m = NUM_LABEL_SEG.match(first)
        if not m and len(row.segs) > 1 and first.strip() in abbr and first.strip() not in NONLABEL:
            m = re.match(r"^\s*(.+?)\s*$", first)       # abbreviation whose full stop the OCR dropped
        row.body_x0 = row.x0
        if m is None and len(row.segs) == 1:
            ma = LABEL_SEG.match(first)
            if ma and ma.group(1) in abbr and ma.group(1) not in NONLABEL:
                m = ma
        if m and (len(row.segs) > 1 or m.group(1) in abbr) and m.group(1) not in NONLABEL:
            lab = m.group(1)
            key = "A Fury (still asleep)" if lab.startswith("A Fury") else lab
            row.label = key
            if len(row.segs) > 1:
                row.body_x0 = row.segs[1][0]
                row.text = clean(" ".join(s[4] for s in row.segs[1:]))
            else:
                row.body_x0 = row.x1
                row.text = ""
        else:
            row.text = clean(" ".join(s[4] for s in row.segs))
            keys = sorted(abbr, key=len, reverse=True)
            mm = re.match(r"^(" + "|".join(re.escape(k) for k in keys) + r")\s?\.\s+(\S.*)$", row.text)
            if mm:
                row.label = mm.group(1)
                row.text = mm.group(2)
                row.body_x0 = row.x0 + 41     # label and text share one OCR segment: no indent measurable
                row.glued = True
            else:
                mn = re.match(r"^(\d{1,2})\.\s+(\S.*)$", row.text)
                if mn and 1 <= int(mn.group(1)) <= 12 and len(row.segs) <= 2:
                    row.label = mn.group(1)
                    row.text = mn.group(2)
                    row.body_x0 = row.x0
                    row.glued = True
        row.kind = "verse"
    return rows


def page_margin(rows):
    xs = sorted(r.x0 for r in rows if r.label is None and r.kind == "verse" and len(r.text) > 8
                and not SCENE_RE.match(r.text) and not DIR_RE.match(r.text)
                and not (r.text.isupper()))
    if not xs:
        return None
    m0 = xs[0]
    cl = [x for x in xs if x <= m0 + 3]
    # skip a lone outlier far left of the real margin
    if len(cl) == 1 and len(xs) > 3 and xs[1] - xs[0] > 6:
        m0 = xs[1]
        cl = [x for x in xs if x <= m0 + 3]
    return statistics.median(cl)


def main():
    import os
    os.makedirs(OUT, exist_ok=True)
    # ------------------------------------------------------------ pagemap
    tops = {}
    allrows = {}
    for pn in range(1, 174):
        rows, top, bottom, amb = build_rows(pn)
        allrows[pn] = (rows, top, bottom, amb)
        tops[pn] = (top, bottom)

    def parse_num(s):
        s = s.replace("I", "1").replace("l", "1").replace("O", "0").replace("!", "1").replace("i", "1")
        return int(s) if s.isdigit() else None

    pm = []
    bad = []
    for pn in range(1, 174):
        top, bottom = tops[pn]
        ocr = top if top else (bottom[0] if bottom and parse_num(bottom[0]) else "")
        val = parse_num(ocr) if ocr else None
        expect = pn - PAGE_OFFSET
        src = "interp"
        if val is not None:
            if val == expect:
                src = "ocr"
            else:
                bad.append((pn, ocr, expect))
        pm.append((pn, expect if 12 <= pn <= 169 else "", src if 12 <= pn <= 169 else "", ocr))
    with open(SRC + r"\pagemap.tsv", "w", encoding="utf-8", newline="\n") as f:
        f.write("pdf_page\tprinted_page\tsource\tocr_number_text\n")
        for pn, pr, src, ocr in pm:
            f.write(f"{pn}\t{pr}\t{src}\t{ocr}\n")
    print("page-number OCR mismatches vs pdf-9:", bad)

    # ------------------------------------------------------------ front
    with open(OUT + r"\00-front-1924.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write("%% Cookson's own front matter in the 1924 volume: a dedication only (pdf p. 8, unnumbered).\n")
        f.write("%% No preface, introduction, notes or cast lists are printed in this volume.\n")
        f.write("## DEDICATION\n")
        f.write("TO\n")
        f.write("C. C.\n")

    # ------------------------------------------------------------ plays: pass 1
    for play in PLAYS:
        convert_play(play, allrows)

    with open(OUT + r"\convert-notes-1924.tsv", "w", encoding="utf-8", newline="\n") as f:
        f.write("play\tpdf_page\tprinted_page\tkind\ttext\n")
        for n in notes:
            f.write("\t".join(str(x) for x in n) + "\n")


def convert_play(play, allrows):
    name = play["title"]
    abbr = play["abbr"]
    pages = list(range(play["first"], play["last"] + 1))
    # pass 1: classify, compute margins and label offsets
    pdata = {}
    label_offsets = []
    for pn in pages:
        rows = allrows[pn][0]
        classify_rows(rows, play, None)
        for r in rows:
            r.kind = "verse"
        pdata[pn] = rows
    # identify structural rows
    for pn in pages:
        rows = pdata[pn]
        for r in rows:
            t = r.text
            if r.label is None and pn == play["first"] and t.replace(".", "").replace(" ", "") == name:
                r.kind = "title"
            elif r.label is None and re.fullmatch(r"[A-Z][A-Z \-]{2,}(\s?\.)?", t) and \
                    not t.startswith("A ") and len(t.replace(" ", "").replace(".", "")) >= 3:
                r.kind = "caps"
            elif r.label is None and SCENE_RE.match(t):
                r.kind = "scene"
        margin = page_margin(rows)
        for r in rows:
            r.indent = 0
        pdata[pn] = (rows, margin)
        for r in rows:
            if r.label and margin is not None:
                label_offsets.append(r.body_x0 - margin)
    # typical label->text offset
    c = Counter(round(x) for x in label_offsets)
    lab_off = statistics.median(label_offsets)
    mode = c.most_common(1)[0][0]
    print(f"{name}: label text offset median {lab_off:.1f} mode {mode}")
    lab_off = mode

    out = []          # list of strings
    state = dict(blank=False, page=None)
    unresolved = Counter()
    counts = Counter()
    cur_printed = None
    last_kind = None    # last emitted content kind: 'verse','dir','speaker','scene','persons',None
    prev_verse_row = None
    prev_emit_page = None
    pending_page = None

    def emit(s):
        out.append(s)

    def flush_blank():
        if out and out[-1] != "":
            emit("")

    # normal pitch
    pitches = []
    for pn in pages:
        rows, _ = pdata[pn]
        vs = [r for r in rows if r.kind == "verse"]
        for a, b in zip(vs, vs[1:]):
            d = b.y - a.y
            if 8 < d < 14:
                pitches.append(d)
    pitch = statistics.median(pitches)
    first_ys = []
    for pn in pages:
        rows, _ = pdata[pn]
        if rows:
            first_ys.append(rows[0].y)
    top_y = statistics.median(first_ys)
    print(f"{name}: pitch {pitch:.1f} top_y {top_y:.1f}")
    widths = []
    for pn in pages:
        rows, margin = pdata[pn]
        for r in rows:
            if r.kind == "verse" and r.label is None and margin is not None:
                widths.append(r.x1 - margin)
    widths.sort()
    W = widths[int(len(widths) * 0.97)]
    print(f"{name}: text width W {W:.0f}")

    last_numbered = False
    prev_row = None      # previous verse row structure for turnover test: (row, margin, outline index)
    last_verse_idx = None
    last_verse_info = None

    def start_page(pn):
        nonlocal pending_page
        printed = pn - PAGE_OFFSET
        pending_page = printed

    for pn in pages:
        rows, margin = pdata[pn]
        printed = pn - PAGE_OFFSET
        pending_page = printed
        cur_printed = printed
        page_top_row = True
        amb = allrows[pn][3]
        for (m, y) in amb:
            note(name, pn, printed, "dash-ambiguous", f"dash/hyphen glyph length {m}pt at y={y:.0f}: kept as hyphen")
        i = 0
        nrows = len(rows)
        prev_in_page = None
        while i < nrows:
            r = rows[i]
            i += 1
            # split trailing bracketed direction inside a row (segments after the first)
            trailing_dir = None
            if r.kind == "verse" and len(r.segs) > (2 if r.label else 1):
                k0 = 2 if r.label else 1
                for k in range(k0, len(r.segs)):
                    if r.segs[k][4].lstrip().startswith("["):
                        trailing_dir = clean(" ".join(s[4] for s in r.segs[k:]))
                        r.text = clean(" ".join(s[4] for s in r.segs[(1 if r.label else 0):k]))
                        break
            mg = re.search(r"(?<=[!?.;,:”’])(Exit|Exeunt)\.$", r.text)
            if mg and r.kind == "verse":
                trailing_dir = (trailing_dir + " " if trailing_dir else "") + mg.group(0)
                r.text = r.text[:mg.start()].rstrip()
            if r.kind == "verse" and (r.text.startswith("BRISTOL") or re.fullmatch(r"\d{1,2}", r.text)):
                note(name, pn, printed, "junk-row-dropped", r.text)
                continue
            first_on_page = page_top_row
            page_top_row = False

            def put_page():
                nonlocal pending_page
                if pending_page is not None:
                    emit(f"@page {pending_page}")
                    pending_page = None

            # ---- structural kinds
            if r.kind == "title":
                emit(f"# {name}")
                put_page()
                last_kind = "title"
                prev_row = None
                continue
            if r.kind == "scene":
                flush_blank()
                put_page()
                emit(f"@scene {r.text}")
                last_kind = "scene"
                counts["scene"] += 1
                prev_row = None
                continue
            if r.kind == "caps":
                flush_blank()
                put_page()
                label = re.sub(r"\s?\.$", "", r.text).strip()
                emit(f"@speaker {label}")
                counts["speeches"] += 1
                last_kind = "speaker"
                prev_row = None
                continue
            # ---- directions
            t = r.text
            is_dir = False
            if r.label is None:
                ind = (r.x0 - margin) if margin is not None else 0
                if ind >= 20 and len(t.split()) <= 12 and t.endswith(".") and DIR_VERB_RE.match(t):
                    is_dir = True
                if CHAR_VERB_RE.match(t) and ind >= 4 and t.endswith(".") and len(t.split()) <= 10:
                    is_dir = True
                if t.startswith(("A shriek is heard", "The Judges cast", "Agamemnon and Clytæmnestra enter",
                                  "Orestes drags")):
                    is_dir = True
                if DIR_RE.match(t) and (ind >= 4 or t.startswith("[") or t.startswith("Exit") or
                                         t.startswith("Exeunt") or t.startswith("Enter") or
                                         t.startswith("(To")):
                    is_dir = True
            if is_dir:
                # gather continuation rows until terminal punctuation
                text = t
                # a parenthesised direction followed by verse text on the same row is inline
                mp = re.match(r"^(\([^)]*\))\s+(\S.*)$", text)
                if mp:
                    put_page()
                    emit("_" + mp.group(1) + "_ " + mp.group(2))
                    counts["verse"] += 1
                    last_kind = "verse"
                    prev_row = (pn, r, len(out) - 1)
                    note(name, pn, printed, "inline-italic", f"inline direction at line start: {mp.group(1)}")
                    continue
                while i < nrows and rows[i].label is None and rows[i].kind == "verse" and (
                        rows[i].text[:1].islower() or
                        re.search(r"\b(the|a|an|of|to|with|and|in|on|his|her|over|by|at|from|followed|into|before|behind)$", text)) \
                        and not text.endswith("]"):
                    text += " " + rows[i].text
                    i += 1
                put_page()
                emit(f"@dir {text}")
                counts["dir"] += 1
                last_kind = "dir"
                prev_row = None
                continue
            # ---- verse (possibly with speaker label)
            if r.label is not None:
                key = r.label
                if key in abbr:
                    full = abbr[key]
                elif key.isdigit() or key == "I":
                    n = 1 if key == "I" else int(key)
                    full = f"CHORUS ({n})"
                    note(name, pn, printed, "numbered-speaker", f'printed label "{n}." rendered as @speaker {full}')
                else:
                    full = key.upper()
                    unresolved[key] += 1
                    note(name, pn, printed, "unresolved-abbr", f"label {key!r} not in abbreviation map")
                flush_blank()
                put_page()
                emit(f"@speaker {full}")
                counts["speeches"] += 1
                last_kind = "speaker"
                prev_row = None
                ind_pt = (r.body_x0 - (r.segs[0][2] + 9.5)) if margin is not None else 0
                if r.glued:
                    ind_pt = 0
                if key.isdigit() or key == "I":
                    ind_pt = (r.body_x0 - margin) if margin is not None else 0
                    if r.glued:
                        ind_pt = (r.x0 - margin) if margin is not None else 0
                is_label_row = True
            else:
                ind_pt = (r.x0 - margin) if margin is not None else 0
                is_label_row = False
            if r.label is not None and r.text == "":
                continue            # label alone on its row: the speech text follows on later rows
            indent_em = 0
            if ind_pt >= 6:
                indent_em = max(1, round(ind_pt / EM))
            if indent_em > 8:
                note(name, pn, printed, "indent-capped", f"indent {indent_em} em capped to 8: {r.text[:40]}")
                indent_em = 8
            # stray lone quote row
            if r.text in ('"', "“", "”"):
                if i < nrows:
                    nxt = rows[i]
                    if r.x0 < (margin or 0) + 40:
                        if nxt.text[:1] in "“”‘":
                            note(name, pn, printed, "stray-quote-dropped",
                                 f"duplicate quote mark row dropped before: {nxt.text[:40]}")
                        else:
                            nxt.text = "“" + nxt.text
                            nxt.stray = True
                            note(name, pn, printed, "stray-quote-attached",
                                 f"lone opening quote prefixed to: {nxt.text[:40]}")
                    else:
                        nxt.text = nxt.text + "”"
                        nxt.stray = True
                        note(name, pn, printed, "stray-quote-attached",
                             f"lone closing quote (right margin) appended to: {nxt.text[:40]}")
                continue
            if re.match(r"^1[“”]", r.text):
                r.text = "“" + r.text[2:].lstrip()
                note(name, pn, printed, "ocr-1-before-quote", f"leading '1\"' read as opening quote: {r.text[:40]}")
                r.stray = True
            # turnover?
            joined = False
            if (not is_label_row and prev_row is not None and not last_numbered and prev_row[0] == pn and margin is not None
                    and last_kind == "verse"):
                pr = prev_row[1]
                delta = (r.x0 - pr.x0) if (pr.x0 - margin) > 5 and pr.label is None else ind_pt
                hy = out[prev_row[2]].endswith("-") and (r.x1 - margin) <= 0.62 * W and (r.y - pr.y) < pitch * 1.3
                if (4 <= delta <= 27 and (pr.x1 - margin) >= W - 28 and (r.x1 - margin) <= 0.62 * W
                        and (r.y - pr.y) < pitch * 1.3) or hy:
                    # join onto previous output line
                    prev = out[prev_row[2]]
                    if prev.endswith("-"):
                        out[prev_row[2]] = prev + r.text
                    else:
                        out[prev_row[2]] = prev + " " + r.text
                    prev_row = (pn, r, prev_row[2])
                    counts["turnovers"] += 1
                    joined = True
                    if prev.endswith("-"):
                        note(name, pn, printed, "line-end-hyphen-joined", out[prev_row[2]])
            if joined:
                continue
            # blank between stanzas
            if not is_label_row and last_kind == "verse" and prev_row is not None:
                if prev_row[0] == pn and (r.y - prev_row[1].y) > pitch * 1.45:
                    flush_blank()
                elif prev_row[0] != pn and first_on_page and (r.y - top_y) > pitch * 0.7:
                    flush_blank()
            elif not is_label_row and last_kind == "verse" and first_on_page and prev_row is None:
                pass
            elif not is_label_row and last_kind in ("dir",) and False:
                pass
            if not is_label_row and last_kind in ("speaker",) and False:
                pass
            if not is_label_row and last_kind == "verse" and prev_row is None:
                pass
            if r.label is not None:
                for ph in ("Within the palace.", "(disclosing himself)"):
                    if r.text.startswith(ph):
                        r.text = "_" + ph + "_" + r.text[len(ph):]
                        note(name, pn, printed, "inline-italic", f"italic phrase after label: {ph}")
            out_text = r.text
            mp2 = re.match(r"^\(((?:To|With|Aside|Aloud|disclosing|pointing|to)[^)]*)\)\s*(.*)$", out_text)
            if mp2:
                if not mp2.group(2):
                    put_page()
                    emit("@dir (" + mp2.group(1) + ")")
                    counts["dir"] += 1
                    last_kind = "dir"
                    prev_row = None
                    continue
                out_text = "_(" + mp2.group(1) + ")_" + (" " if not mp2.group(2).startswith(("—", "-")) else "") + mp2.group(2)
                note(name, pn, printed, "inline-italic", f"inline direction at line start: ({mp2.group(1)})")
            put_page()
            line = " " * (2 * indent_em) + out_text
            emit(line)
            counts["verse"] += 1
            if r.stray:
                emit(f"%% FLAG: p. {printed} (pdf {pn}) a lone quote mark in the text layer was attached to this line; check image")
                flagged_conv["stray-quote"] += 1
            if indent_em == 8 and ind_pt / EM > 8.5:
                emit(f"%% indent capped at 8 em (print: about {round(ind_pt / EM)} em)")
            last_kind = "verse"
            prev_row = (pn, r, len(out) - 1)
            last_numbered = is_label_row and (r.label.isdigit() or r.label == "I")
            if trailing_dir:
                put_page()
                emit(f"@dir {trailing_dir}")
                counts["dir"] += 1
                last_kind = "dir"
                prev_row = None
            # suspicious characters
            if re.search(r"[0-9|~*{}<>_\\\\/@#^+=]|[^\x00-\u024f—’‘“”…]", out_text):
                note(name, pn, printed, "suspect-char", out_text)

    # post: warnings for unusual lines
    lines = out
    # mid-row speaker abbreviations
    abre = re.compile(r"(?<=[a-z,;:!?.]) (" + "|".join(sorted(set(k for k in abbr), key=len, reverse=True)) + r") ?\. ")
    # write
    fn = OUT + "\\" + play["file"]
    with open(fn, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines).rstrip("\n") + "\n")
    print(f"{name}: wrote {fn}; counts {dict(counts)}; unresolved {dict(unresolved)}; converter flags {dict(flagged_conv)}")
    # page continuity
    pg = [int(l.split()[1]) for l in lines if l.startswith("@page ")]
    gaps = [(a, b) for a, b in zip(pg, pg[1:]) if b != a + 1]
    print(f"{name}: @page {pg[0]}..{pg[-1]} count {len(pg)} gaps {gaps}")


if __name__ == "__main__":
    main()
