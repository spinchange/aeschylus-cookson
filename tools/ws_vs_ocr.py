"""Compare raw/0[1-4]*.txt (from Wikisource) with the IA djvu.txt OCR of the 1922 scan.

Writes raw/flags-1922.tsv and inserts '%% FLAG: WS/OCR ...' lines into the raw files
(idempotent: earlier lines starting '%% FLAG: WS/OCR' are removed first).
Run after ws_convert.py:  python -I ws_vs_ocr.py [--dry]
"""
import difflib
import os
import re
import sys
import unicodedata
from collections import Counter

RAW = r"D:\bindery\private\aeschylus_plays_g-m-cookson\raw"
OCR = r"D:\bindery\sources\aeschylus_plays_g-m-cookson\1922-blackwell\fourplayssupplia00aescuoft_djvu.txt"
PLAYS = [
    ("01-suppliant-maidens.txt", "the suppliant maidens", "zeus the suppliants god be gracious"),
    ("02-persians.txt", "the persians", "we are the faithful ministers"),
    ("03-seven-against-thebes.txt", "the seven against thebes", "burghers of cadmus seasonable"),
    ("04-prometheus-bound.txt", "prometheus bound", "now have we journeyed to a spot"),
]
PREFIX = "%% FLAG: WS/OCR"
DRY = "--dry" in sys.argv
SHOW = "--show" in sys.argv


def norm_word_text(s):
    s = s.replace("\u00c6", "ae").replace("\u00e6", "ae").replace("\u0152", "oe").replace("\u0153", "oe")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = re.sub(r"[-\u2010-\u2015_]", " ", s)
    s = re.sub(r"[^a-z\s]", "", s)
    return s.split()


def tokens_of(text):
    """list of (norm, orig) from free text"""
    out = []
    for w in re.split(r"\s+", text):
        for n in norm_word_text(w):
            out.append((n, w))
    return out


# ---------- WS side ----------
def load_ws(fname):
    with open(os.path.join(RAW, fname), encoding="utf-8") as f:
        lines = f.read().split("\n")
    lines = [l for l in lines if not l.startswith(PREFIX)]
    toks = []  # (norm, orig, lineidx, page)
    page = None
    for i, l in enumerate(lines):
        if l.startswith("@page"):
            page = l.split()[1]
            continue
        if l.startswith("%%") or l.startswith("# ") or not l.strip():
            continue
        t = l
        for pre in ("@speaker ", "@scene ", "@dir "):
            if t.startswith(pre):
                t = t[len(pre):]
        t = t.replace("[^", " ")
        for n, o in tokens_of(t):
            toks.append((n, o, i, page))
    return lines, toks


# ---------- OCR side ----------
HEAD_RE = re.compile(r"^\s*(\S{1,6}\s+)?(aeschylus|the\s+suppliant\s+maidens|the\s+persians|the\s+seven\s+against\s+thebes|prometheus\s+bound)(\s+\S{1,6})?\s*$", re.I)


def load_ocr():
    with open(OCR, encoding="utf-8") as f:
        raw = f.read()
    lines = raw.split("\n")
    return lines


def slice_ocr(lines):
    """return {fname: [(norm, orig, lineno)]}"""
    # find anchors
    flat = [" ".join(norm_word_text(l)) for l in lines]
    anchors = []
    for fname, title, first in PLAYS:
        fw = first.split()
        found = None
        for i in range(len(lines)):
            joined = " ".join(" ".join(flat[i:i + 4]).split())
            if joined.startswith(" ".join(fw[:5])) or difflib.SequenceMatcher(None, joined[:len(first)], first).ratio() > 0.9:
                if True:
                    found = i
                    break
        if found is None:
            raise SystemExit("anchor not found for " + fname)
        # walk back to the title/scene line (max 12 lines)
        start = found
        for j in range(found - 1, max(found - 14, 0), -1):
            if difflib.SequenceMatcher(None, flat[j], title).ratio() > 0.8:
                start = j
                break
        else:
            start = found - 6
        anchors.append(start)
    end_marker = next(i for i in range(len(lines) - 1, 0, -1) if " ".join(lines[i].split()).startswith("PA Aeschylus"))
    anchors.append(end_marker)
    res = {}
    for k, (fname, _t, _f) in enumerate(PLAYS):
        seg = []
        for i in range(anchors[k], anchors[k + 1]):
            l = lines[i]
            if HEAD_RE.match(l):
                continue
            if re.match(r"^\s*\d+\s*$", l):
                continue
            l2 = re.sub(r"(?<!\S)[1|]+(?!\S)", "I", l)
            l2 = re.sub(r"(?<!\S)[1|]+(?=\s)", "I", l2)
            l2 = re.sub(r"(?<!\S)0(?!\S)", "O", l2)
            for n, o in tokens_of(l2):
                seg.append((n, o, i + 1))
        res[fname] = seg
    return res


CANON = str.maketrans({"i": "l", "j": "l", "h": "b", "c": "e", "v": "y", "t": "l", "f": "l", "u": "n", "o": "e", "k": "l"})


def canon(w):
    return w.translate(CANON).replace("rn", "m")


def sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def main():
    ocr_lines = load_ocr()
    ocr_by_play = slice_ocr(ocr_lines)
    ws_all = {}
    ws_vocab = Counter()
    for fname, _t, _f in PLAYS:
        lines, toks = load_ws(fname)
        ws_all[fname] = (lines, toks)
        ws_vocab.update(t[0] for t in toks)
    ocr_vocab = Counter()
    for seg in ocr_by_play.values():
        ocr_vocab.update(t[0] for t in seg)

    tsv = ["play\tpage\tline\tws_reading\tocr_reading\tkind"]
    summary = {}
    for fname, _t, _f in PLAYS:
        lines, wt = ws_all[fname]
        ot = ocr_by_play[fname]
        a = [t[0] for t in wt]
        b = [t[0] for t in ot]
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        inserts = {}  # lineidx -> [flag text]
        kinds = Counter()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            wa = a[i1:i2]
            ob = b[j1:j2]
            ws_txt = " ".join(t[1] for t in wt[i1:i2])
            ocr_txt = " ".join(t[1] for t in ot[j1:j2])
            kind = None
            if tag == "replace":
                if len(wa) == 1 and len(ob) == 1:
                    w, o = wa[0], ob[0]
                    if canon(w) == canon(o):
                        kind = None
                    elif o in ws_vocab and w != o:
                        kind = "word"
                    elif (o == w + "s" or w == o + "s") and min(len(w), len(o)) >= 4:
                        kind = "word"
                    elif sim(w, o) < 0.5:
                        kind = "word"
                    else:
                        kind = None  # OCR noise
                        if SHOW:
                            print("dropped", fname, w, o)
                else:
                    cw, co = "".join(wa), "".join(ob)
                    if cw == co:
                        kind = None  # split/join only
                    elif sim(cw, co) >= 0.8:
                        kind = None
                        if SHOW:
                            print("droppedblock", fname, " ".join(wa), "|", " ".join(ob))
                    else:
                        # drop OCR-only junk: noise if every OCR token unknown and short
                        kind = "block"
            elif tag == "delete":
                kind = "ws-extra"
            elif tag == "insert":
                if all((o not in ws_vocab) or (len(o) <= 1 and o not in ("a", "o")) for o in ob):
                    kind = None
                else:
                    kind = "ocr-extra"
            if kind is None:
                continue
            kinds[kind] += 1
            # anchor line
            if tag == "insert":
                idx = i1 - 1 if i1 > 0 else 0
            else:
                idx = i1
            tok = wt[idx]
            lineidx, page = tok[2], tok[3]
            ltxt = lines[lineidx].strip()
            if tag == "insert":
                ws_txt = ""
            if tag == "delete":
                ocr_txt = ""
            tsv.append("\t".join([fname, str(page), ltxt, ws_txt, ocr_txt, kind]))
            msg = '%s p. %s: WS "%s" / OCR "%s" (%s)' % (PREFIX, page, ws_txt or "-", ocr_txt or "-", kind)
            inserts.setdefault(lineidx, []).append(msg)
        # transcription-artefact patterns (not word differences)
        pg = None
        for i, l in enumerate(lines):
            if l.startswith("@page"):
                pg = l.split()[1]
            if l.startswith(("%%", "@page")):
                continue
            m = re.search(r"[a-z]- [a-z]|\s\.[a-z]{2,}|[a-z] [‘’]st", l)
            if m:
                kinds["artefact"] += 1
                tsv.append("	".join([fname, str(pg), l.strip(), m.group(0), "", "artefact"]))
                inserts.setdefault(i, []).append('%s p. %s: odd spacing/punctuation "%s" in WS text (stray hyphen or space?); check against scan (artefact)' % (PREFIX, pg, m.group(0)))
        # rewrite file
        out = []
        for i, l in enumerate(lines):
            out.append(l)
            for m in inserts.get(i, []):
                out.append(m)
        while out and out[-1] == "":
            out.pop()
        if not DRY:
            with open(os.path.join(RAW, fname), "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(out) + "\n")
        summary[fname] = (len(a), len(b), dict(kinds))
    if not DRY:
        with open(os.path.join(RAW, "flags-1922.tsv"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(tsv) + "\n")
    for k, v in summary.items():
        print(k, "WS tokens", v[0], "OCR tokens", v[1], v[2])
    print("total flag rows", len(tsv) - 1)


if __name__ == "__main__":
    main()
