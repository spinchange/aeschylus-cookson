#!/usr/bin/env python
"""Compare the 1924 raw plays with the Everyman 1970 witness (words only) and flag disagreements.

Run:  python -I tools/pdf_vs_everyman.py
Reads  raw/05-agamemnon.txt, raw/06-choephoroe.txt, raw/07-eumenides.txt
and the Everyman djvu text (witness only; nothing is copied into the book text).
Inserts `%% FLAG: ... Everyman diff: ...` lines after the 1924 line concerned (idempotent: earlier
Everyman-diff flags are removed first) and writes raw/flags-1924.tsv.

Ignored on both sides: speaker labels, stage directions (1924 italic dirs vs Everyman bracketed ones),
line numbers, running heads, punctuation, case, apostrophes, ae-ligature, spacing-only differences
(words run together or split). Everyman's own cast lists, scene lines and notes are outside the ranges.
"""
import difflib
import re
import sys

RAW = r"D:\bindery\private\aeschylus_plays_g-m-cookson\raw"
WIT = r"D:\bindery\sources\aeschylus_plays_g-m-cookson\1970-everyman-witness\aeschylusplays0000gmco_djvu.txt"
MARK = "Everyman diff:"

PLAYS = [
    ("05-agamemnon.txt", "AGAMEMNON", r"I have made suit to Heaven", r"^CHOEPHOROE\s*$"),
    ("06-choephoroe.txt", "CHOEPHOROE", r"O Chthonian Hermes, Steward", r"^EUMENIDES\s*$"),
    ("07-eumenides.txt", "EUMENIDES", r"Before all Gods my punctual prayer", None),
]


def norm(tok):
    t = tok.lower().replace("æ", "ae").replace("œ", "oe").replace("ǣ", "ae")
    return re.sub(r"[^a-z0-9]", "", t)


def split_words(text):
    out = []
    for w in re.split(r"[\s\-—–]+", text):
        n = norm(w)
        if n:
            out.append((w, n))
    return out


# ------------------------------------------------------------------ witness
def witness_lines():
    return open(WIT, encoding="utf-8", errors="replace").read().split("\n")


CAPS = re.compile(r"^[A-Z][A-Z .,'’()\-]*$")
RUNHEAD = re.compile(r"^(\d{3}\s+AESCHYLUS: PLAYS|AESCHYLUS: PLAYS\s*\d*|(AGAMEMNON|CHOEPHOROE|EUMENIDES)\b.{0,14})$")
DIRSTART = re.compile(r"^(Enter\b|Exit\b|Exeunt\b|Re-enter\b)")
NOISE = re.compile(r"^[IlOo0-9|{}*°.:;,!'\"\[\]-]+$")


def witness_play(lines, start_pat, end_pat):
    s = next(i for i, l in enumerate(lines) if re.search(start_pat, l))
    e = len(lines)
    if end_pat:
        e = next(i for i in range(s, len(lines)) if re.match(end_pat, lines[i]))
    else:
        e = next(i for i in range(s, len(lines)) if "All-seeing Zeus hath wrought" in lines[i]) + 3
    words = []
    for l in lines[s:e]:
        t = l.strip()
        if not t:
            continue
        if re.fullmatch(r"[\d\s]+", t):
            continue
        if RUNHEAD.match(t) or CAPS.match(t):
            continue
        if DIRSTART.match(t):
            continue
        if t.startswith("["):
            t = re.sub(r"^\[[^.\]]*[.\]]", " ", t)     # leading direction, closed or not
        t = re.sub(r"\[[^\]]*\]", " ", t)
        t = re.sub(r"\s+\d{1,4}\s*$", "", t)
        words.extend(split_words(t))
    return words


# ------------------------------------------------------------------ 1924 raw
def raw_words(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    words = []        # (token, norm, line_index)
    for idx, l in enumerate(lines):
        if not l or l.startswith(("@", "%%", "#", "##")):
            continue
        t = re.sub(r"_[^_]*_", " ", l)
        prev_end = 0
        for m in re.finditer(r"[^\s\-—–]+", t):
            n = norm(m.group(0))
            if not n:
                continue
            sep = t[prev_end:m.start()]
            hy = bool(words) and sep == "-"          # joined to the previous word by a hyphen
            words.append((m.group(0), n, idx, hy))
            prev_end = m.end()
    return lines, words


def page_of(lines, idx):
    p = None
    for l in lines[:idx + 1]:
        if l.startswith("@page "):
            p = int(l.split()[1])
    return p


def lev_ratio(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def short(ws, limit=14):
    if len(ws) <= limit:
        return " ".join(ws)
    return " ".join(ws[:8]) + " ... " + " ".join(ws[-4:]) + f" [{len(ws)} words]"


def main():
    wl = witness_lines()
    tsv = ["play\tprinted_page\tpdf_page\tline\t1924_reading\teveryman_reading\tkind"]
    total = {}
    for fn, name, sp, ep in PLAYS:
        path = RAW + "\\" + fn
        lines, wa = raw_words(path)
        # drop earlier auto flags
        had = [l for l in lines if l.startswith("%% FLAG:") and MARK in l]
        if had:
            lines = [l for l in lines if not (l.startswith("%% FLAG:") and MARK in l)]
            lines, wa = (lines, None)
            open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
            lines, wa = raw_words(path)
        wb = witness_play(wl, sp, ep)
        a = [x[1] for x in wa]
        b = [x[1] for x in wb]
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
        flags = []      # (line_idx, text, a_read, b_read, kind)
        nspace = 0
        nnoise = 0
        ndir = 0
        dirtext = set()
        for l in lines:
            if l.startswith(("@dir ", "@scene ", "@speaker ")):
                ws = [norm(w) for w in re.split(r"[\s\-]+", l.split(" ", 1)[1]) if norm(w)]
                for x in range(len(ws)):
                    for y in range(x + 1, len(ws) + 1):
                        dirtext.add(" ".join(ws[x:y]))
        for tag, i1, i2, j1, j2 in ops:
            ar = [wa[i][0] for i in range(i1, i2)]
            br = [wb[j][0] for j in range(j1, j2)]
            if "".join(a[i1:i2]) == "".join(b[j1:j2]):
                if (i2 - i1) >= 2 and (j2 - j1) == 1 and all(wa[i][3] for i in range(i1 + 1, i2)):
                    spacing_flag = "hyphenation-1924"      # hyphenated in 1924, one word in Everyman
                elif (i2 - i1) == 1 and (j2 - j1) >= 2 and len(a[i1]) >= 6 and "'" not in wa[i1][0]                         and "’" not in wa[i1][0] and all(len(x) >= 2 for x in b[j1:j2]):
                    spacing_flag = "run-together-1924"      # 1924 words run together
                else:
                    nspace += 1
                    continue
            else:
                spacing_flag = False
            if tag == "insert" and (br[0][:1] in "[({" or all(w.isupper() and len(w) >= 2 for w in br)
                                    or " ".join(b[j1:j2]) in dirtext):
                ndir += 1            # Everyman prints directions / speaker names inside the text
                continue
            if tag == "insert" and all(NOISE.match(w) or re.search(r"\d|AESCHYLUS|PLAYS", w)
                                       for w in br):
                nnoise += 1          # Everyman-only OCR debris (line numbers, running heads)
                continue
            if spacing_flag:
                kind = spacing_flag
            elif tag == "replace" and (i2 - i1) == 1 and (j2 - j1) == 1:
                kind = "similar-word" if lev_ratio(a[i1], b[j1]) >= 0.7 else "different-word"
            elif tag == "replace":
                kind = "phrase"
            elif tag == "delete":
                kind = "1924-extra"
            else:
                kind = "Everyman-extra"
            if i2 > i1:
                li = wa[i1][2]
            else:
                li = wa[i1 - 1][2] if i1 > 0 else wa[0][2]
            flags.append((li, ar, br, kind, i1))
        # insert flags (descending line order)
        by_line = {}
        for f in flags:
            by_line.setdefault(f[0], []).append(f)
        newlines = []
        records = []
        for idx, l in enumerate(lines):
            newlines.append(l)
            for f in by_line.get(idx, []):
                _, ar, br, kind, _i = f
                pr = page_of(lines, idx)
                ctx = lines[idx].strip()
                txt = (f"%% FLAG: p. {pr} (pdf {pr + 9}) {MARK} 1924 \"{short(ar)}\" vs Everyman "
                       f"\"{short(br)}\" [{kind}]")
                newlines.append(txt)
                records.append((len(newlines) - 1 - 1, pr, ar, br, kind))
        open(path, "w", encoding="utf-8", newline="\n").write("\n".join(newlines).rstrip("\n") + "\n")
        for ln, pr, ar, br, kind in records:
            tsv.append(f"{name}\t{pr}\t{pr + 9}\t{ln + 1}\t{short(ar, 30)}\t{short(br, 30)}\t{kind}")
        kinds = {}
        for r in records:
            kinds[r[4]] = kinds.get(r[4], 0) + 1
        total[name] = (len(a), len(b), len(records), nspace, kinds)
        print(name, "1924 words", len(a), "Everyman words", len(b), "flags", len(records),
              "space-only diffs ignored", nspace, "witness debris ignored", nnoise, "dir-text ignored", ndir, kinds)
    open(RAW + r"\flags-1924.tsv", "w", encoding="utf-8", newline="\n").write("\n".join(tsv) + "\n")


if __name__ == "__main__":
    main()
