"""Convert Wikisource Page: wikitext (Cookson 1922) to the CONVENTIONS plain-text layer.

Usage: python -I ws_convert.py
Writes raw/00-front-1922.txt, raw/01..04 plays.  Never touches sources/.
"""
import os
import re
import sys

SRC = r"D:\bindery\sources\aeschylus_plays_g-m-cookson\wikisource\pages"
OUT = r"D:\bindery\private\aeschylus_plays_g-m-cookson\raw"
OFFSET = 12  # printed page = djvu page - 12 (verified against {{rh}} below)

PLAYS = [
    ("01-suppliant-maidens.txt", 13, 69),
    ("02-persians.txt", 70, 121),
    ("03-seven-against-thebes.txt", 122, 173),
    ("04-prometheus-bound.txt", 174, 224),
]
ELISIONS = ("tis", "twas", "twere", "twill", "twixt", "neath", "gainst", "em",
            "mid", "bove", "round", "gan", "scaped", "ell", "mong", "twould", "twas", "twill")

problems = []


def read_page(n):
    with open(os.path.join(SRC, "%03d.wiki" % n), encoding="utf-8") as f:
        return f.read()


def quality(raw):
    m = re.search(r'pagequality level="(\d)"', raw)
    return int(m.group(1)) if m else -1


def printed_number(raw, n):
    m = re.search(r"\{\{rh\|([^|}]*)\|([^|}]*)\|([^|}]*)\}\}", raw)
    nums = []
    if m:
        for g in m.groups():
            if g.strip().isdigit():
                nums.append(int(g))
    if nums:
        p = nums[0]
        if p != n - OFFSET:
            problems.append("page %d: rh says %d, offset says %d" % (n, p, n - OFFSET))
        return p
    return n - OFFSET


def body_of(raw):
    b = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    b = re.sub(r"<!--.*?-->", "", b, flags=re.S)
    b = re.sub(r"\{\{dhr(\|[^}]*)?\}\}", "", b)
    b = b.replace("{{nop}}", "")
    return b


def curl(s):
    # double quotes
    out = []
    for i, ch in enumerate(s):
        if ch == '"':
            prev = s[i - 1] if i else " "
            out.append("\u201c" if (prev.isspace() or prev in "([\u2014-") else "\u201d")
        else:
            out.append(ch)
    s = "".join(out)
    res = []
    for i, ch in enumerate(s):
        if ch == "'":
            prev = s[i - 1] if i else " "
            rest = s[i + 1:]
            if prev.isalnum() or prev in ".,;:!?)]\u201d\u2019":
                res.append("\u2019")
            elif any(rest.lower().startswith(e) and not rest[len(e):len(e) + 1].isalpha() for e in ELISIONS):
                res.append("\u2019")
            elif rest[:1].isalnum() or rest[:1] in "\u2018\u201c":
                res.append("\u2018")
            else:
                res.append("\u2019")
        else:
            res.append(ch)
    return "".join(res)


def inline(s, flags):
    """Convert inline templates/italics; returns text (no leading gap handling)."""
    # sic templates
    def sic2(m):
        flags.append('misprint kept as printed: "%s" (WS corrects to "%s")' % (m.group(1), m.group(2)))
        return m.group(1)
    s = re.sub(r"\{\{SIC\|([^|}]*)\|([^|}]*)\}\}", sic2, s, flags=re.I)
    if re.search(r"\{\{sic\}\}", s, flags=re.I):
        flags.append("Wikisource marks a misprint ({{sic}}) at this word; kept as transcribed")
        s = re.sub(r"\{\{sic\}\}", "", s, flags=re.I)
    s = re.sub(r"\{\{bar\|[^}]*\}\}", "\u2014", s)
    # small caps -> caps (innermost first)
    for _ in range(3):
        s = re.sub(r"\{\{sc\|([^{}]*)\}\}", lambda m: m.group(1).upper(), s)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"''(.+?)''", r"_\1_", s)
    return s


def tidy(s):
    s = re.sub(r"\s+([;:?!,.])", r"\1", s) if False else s
    s = re.sub(r"[ \t]+([;:?!])", r"\1", s)
    s = re.sub(r" ,", ",", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return curl(s.strip())


def gap_indent(line):
    """Strip leading {{gap|Nem}}; return (spaces, rest)."""
    m = re.match(r"\s*\{\{gap\|([\d.]+)em\}\}", line)
    sp = 0
    while m:
        sp += int(round(float(m.group(1)) * 2))
        line = line[m.end():]
        m = re.match(r"\s*\{\{gap\|([\d.]+)em\}\}", line)
    return sp, line


def strip_midgaps(line):
    return re.sub(r"\{\{gap\|[^}]*\}\}", "", line)


class Out:
    def __init__(self):
        self.lines = []

    def add(self, s):
        self.lines.append(s)

    def blank(self):
        # avoid duplicate/leading blanks (ignore @page lines when deciding)
        i = len(self.lines) - 1
        while i >= 0 and self.lines[i].startswith("@page"):
            i -= 1
        if i >= 0 and (self.lines[i].startswith("@speaker") or self.lines[i].startswith("# ")):
            return
        if i >= 0 and self.lines[i] != "":
            # insert blank before any trailing @page markers
            self.lines.insert(i + 1, "")

    def speaker(self, name):
        self.blank()
        self.lines.append("@speaker " + name)


def classify_div(tag):
    if "margin-left:6em" in tag:
        return "dir"
    if "text-indent:-2em" in tag:
        return "scene"
    return "verse"


def convert_pages(first, last, out, title_expected=True):
    stats = {"verse": 0, "speeches": 0, "dirs": 0, "pages": 0}
    flaglist = []
    for n in range(first, last + 1):
        raw = read_page(n)
        q = quality(raw)
        if q not in (3, 4):
            problems.append("page %d quality %d" % (n, q))
        pno = printed_number(raw, n)
        body = body_of(raw)
        # page marker placed lazily before first content line
        pending_page = [True]

        def emit(line, kind="verse"):
            if pending_page[0]:
                out.add("@page %d" % pno)
                pending_page[0] = False
                stats["pages"] += 1
            out.add(line)

        mode = None
        buf = []
        lines = body.split("\n")
        i = 0
        while i < len(lines):
            ln = lines[i]
            i += 1
            st = ln.strip()
            fl = []
            m = re.match(r"<div([^>]*)>(.*)", st)
            if m:
                kind = classify_div(m.group(1))
                rest = m.group(2)
                if kind == "verse":
                    if rest.strip():
                        lines.insert(i, rest)
                    continue
                mode = kind
                buf = []
                if "</div>" in rest:
                    buf.append(rest.replace("</div>", ""))
                    mode_end = True
                else:
                    if rest.strip():
                        buf.append(rest)
                    mode_end = False
                    if not mode_end:
                        continue
                st = None
            elif st.startswith("</div>"):
                if mode in ("dir", "scene"):
                    text = " ".join(b.strip() for b in buf)
                    fl = []
                    text = tidy(inline(text, fl))
                    mode_k = mode
                    mode = None
                    if mode_k == "dir":
                        text = text.replace("_", "")
                        emit("@dir " + text)
                        stats["dirs"] += 1
                    else:
                        emit(scene_or_dir(text, stats))
                    for f in fl:
                        out.add("%% FLAG: " + f + ", p. %d" % pno)
                continue
            if mode in ("dir", "scene"):
                if st is not None and st != "":
                    if "</div>" in st:
                        buf.append(st.replace("</div>", ""))
                        text = " ".join(b.strip() for b in buf)
                        fl = []
                        text = tidy(inline(text, fl))
                        mk = mode
                        mode = None
                        if mk == "dir":
                            emit("@dir " + text.replace("_", ""))
                            stats["dirs"] += 1
                        else:
                            emit(scene_or_dir(text, stats))
                    else:
                        buf.append(st)
                continue
            if st is None:
                # single-line div case handled below
                text = " ".join(b.strip() for b in buf)
                fl = []
                text = tidy(inline(text, fl))
                mk = mode
                mode = None
                if mk == "dir":
                    emit("@dir " + text.replace("_", ""))
                    stats["dirs"] += 1
                else:
                    emit(scene_or_dir(text, stats))
                continue
            if st == "":
                out.blank()
                continue
            if st == "<br />":
                out.blank()
                continue
            # centred things
            m = re.match(r"\{\{c\|(.*)\}\}$", st)
            if m:
                inner = m.group(1)
                if "xx-larger" in inner:
                    title = re.sub(r"\{\{[^|{}]*\|", "", inner)
                    title = re.sub(r"\}+", "", title)
                    if title_expected and not out.lines:
                        out.add("# " + title.upper())
                    else:
                        out.add("# " + title.upper())
                    continue
                if inner.startswith("{{larger|"):
                    t = re.sub(r"\{\{[^|{}]*\|", "", inner)
                    t = re.sub(r"\}+", "", t)
                    out.blank()
                    emit("## " + t.strip())
                    continue
                if inner.startswith("''") or inner.startswith("["):
                    t = tidy(inline(inner, fl)).replace("_", "")
                    out.blank()
                    emit("@dir " + t)
                    stats["dirs"] += 1
                    continue
                # speaker label
                f2 = []
                t = inline(inner, f2)
                t = re.sub(r"\.\s*$", "", t.strip())
                par = re.search(r"\(_(.*?)_\)", t)
                t = t.replace("_", "").strip().upper()
                if par:
                    t = t.replace(par.group(1).upper(), par.group(1))
                if f2:
                    for f in f2:
                        pass
                    sp_flags = f2
                else:
                    sp_flags = []
                if pending_page[0]:
                    out.add("@page %d" % pno)
                    pending_page[0] = False
                    stats["pages"] += 1
                out.speaker(t)
                stats["speeches"] += 1
                for f in sp_flags:
                    out.add("%% FLAG: " + f + ", p. %d" % pno)
                continue
            m = re.match(r"\{\{right\|(.*)\|\d+em\}\}$", st)
            if m:
                t = tidy(inline(m.group(1), fl)).replace("_", "")
                emit("@dir " + t)
                stats["dirs"] += 1
                continue
            # verse line
            sp, rest = gap_indent(st)
            rest = re.sub(r"<br\s*/?>\s*$", "", rest.strip())
            fq = re.match(r"\{\{fqm\|'\|gap=([\d.]+)em\}\}(.*)", rest)
            if fq:
                sp += int(round(float(fq.group(1)) * 2))
                rest = "'" + fq.group(2)
            rest = strip_midgaps(rest)
            fl = []
            text = tidy(inline(rest, fl))
            if not text:
                continue
            emit(" " * sp + text)
            stats["verse"] += 1
            for f in fl:
                out.add("%% FLAG: " + f + ", p. %d" % pno)
    return stats


def scene_or_dir(t, stats):
    if t.startswith("SCENE"):
        return "@scene " + t
    stats["dirs"] += 1
    return "@dir " + t.replace("_", "")


def write(name, lines):
    # collapse trailing blanks
    while lines and lines[-1] == "":
        lines.pop()
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    # front matter: dedication only (djvu 9, unnumbered)
    raw9 = read_page(9)
    d = body_of(raw9)
    d = re.sub(r"\{\{c\|(.*)\}\}", r"\1", d, flags=re.S)
    parts = [p.strip() for p in re.split(r"\n\s*\n", d) if p.strip()]
    front = ["# DEDICATION",
             "%% heading supplied by producer; the printed page (djvu 009, unnumbered) has no title",
             "%% Front matter checked: djvu 5-8 half-title/ad/title/imprint skipped, 11 contents skipped;",
             "%% Cookson wrote no preface, argument or notes in the 1922 volume (only the dedication)."]
    for p in parts:
        t = re.sub(r"\{\{x-larger\|(.*?)\}\}", r"\1", p)
        t = tidy(inline(t, []))
        front.append("")
        front.append(t)
    write("00-front-1922.txt", front)
    summary = {}
    for name, a, b in PLAYS:
        o = Out()
        st = convert_pages(a, b, o)
        write(name, o.lines)
        summary[name] = st
    for k, v in summary.items():
        print(k, v)
    for p in problems:
        print("PROBLEM:", p)


if __name__ == "__main__":
    main()
