#!/usr/bin/env python3
"""Build the ebook of Cookson's Aeschylus: EPUB 3, Kobo KEPUB and Kindle AZW3.

    python tools/build.py              # build/aeschylus-cookson.{epub,kepub.epub,azw3}

Reads text/ (the proofed layer, see CONVENTIONS.md) and corrections.tsv (obvious misprints
corrected at build time; text/ keeps the print). Refuses to build while any `%% FLAG` remains.
The EPUB is validated with epubcheck (set the EPUBCHECK env var to the path of epubcheck.jar), then the
KEPUB (tools/kepub.py) and the AZW3 (Calibre ebook-convert) are made from it.
"""
from __future__ import annotations

import datetime as dt
import html
import io
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / "text"
BUILD = ROOT / "build"
NAME = "aeschylus-cookson"
TITLE = "The Seven Plays of Aeschylus"
SUBTITLE = "Rendered into English verse by G. M. Cookson"
BOOK_ID = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "bindery/aeschylus_plays_g-m-cookson"))
EPUBCHECK = os.environ.get("EPUBCHECK", "")  # path to epubcheck.jar; validation is skipped if unset
TODAY = dt.date.today()

PLAYS = [  # file stem, display title, volume
    ("01-suppliant-maidens", "The Suppliant Maidens", 1922),
    ("02-persians", "The Persians", 1922),
    ("03-seven-against-thebes", "The Seven against Thebes", 1922),
    ("04-prometheus-bound", "Prometheus Bound", 1922),
    ("05-agamemnon", "Agamemnon", 1924),
    ("06-choephoroe", "Choephoroe", 1924),
    ("07-eumenides", "Eumenides", 1924),
]
VOLUMES = {
    1922: ("Four Plays of Aeschylus", "Oxford: B. H. Blackwell, 1922", "00-front-1922"),
    1924: ("Agamemnon, Choephoroe, Eumenides", "London: Chapman &amp; Hall, 1924", "00-front-1924"),
}


# ---------------------------------------------------------------------------
# Text


def load_corrections() -> list[dict]:
    rows = []
    lines = (ROOT / "corrections.tsv").read_text(encoding="utf-8").splitlines()[1:]
    for ln in lines:
        if not ln.strip():
            continue
        play, page, frm, to, note = ln.split("\t")
        rows.append({"play": play, "page": int(page), "from": frm.replace("\\n", "\n"),
                     "to": to.replace("\\n", "\n"), "note": note})
    return rows


LIGATURES = str.maketrans({"æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe"})


def modernize(text: str) -> str:
    """Display spelling: the printed æ/œ ligatures become ae/oe (text/ keeps the print)."""
    return text.translate(LIGATURES)


def apply_corrections(stem: str, text: str, rows: list[dict]) -> str:
    for r in (r for r in rows if r["play"] == stem):
        m = re.search(rf"^@page {r['page']}$", text, re.M)
        if not m:
            raise SystemExit(f"correction: no page {r['page']} in {stem}")
        nxt = re.search(r"^@page \d+$", text[m.end():], re.M)
        end = m.end() + nxt.start() if nxt else len(text)
        section = text[m.start():end]
        # match outside the %% comment lines (which often quote the misprint)
        hits = [h for h in re.finditer(re.escape(r["from"]), section)
                if not section[section.rfind("\n", 0, h.start()) + 1:].startswith("%%")]
        if len(hits) != 1:
            raise SystemExit(f"correction {r['from']!r} found {len(hits)}x on {stem} p. {r['page']}")
        h = hits[0]
        section = section[:h.start()] + r["to"] + section[h.end():]
        text = text[:m.start()] + section + text[end:]
    return text


SMALL_WORDS = {"AND", "OF", "THE"}


def caps_to_sc(m: re.Match) -> str:
    words = m.group(0).split(" ")
    out = []
    for w in words:
        lw = w.lower()
        out.append(lw if w in SMALL_WORDS and out else lw[:1].upper() + lw[1:])
    return f'<span class="sc">{" ".join(out)}</span>'


CAPS = re.compile(r"\b[A-ZÆ][A-ZÆ’\-]+(?: (?:[A-ZÆ][A-ZÆ’\-]+|AND|OF|THE))*\b")


def inline(s: str, sc: bool = False) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"_([^_]+)_", r"<i>\1</i>", s)
    if sc:
        s = CAPS.sub(caps_to_sc, s)
    return s


def speaker(name: str) -> str:
    m = re.match(r"(.*?)\s*(\(.*\))?$", name)
    base, extra = m.group(1), m.group(2) or ""
    words = [w.lower() if (w in SMALL_WORDS and i) else w.capitalize() for i, w in enumerate(base.split())]
    words = ["-".join(p.capitalize() for p in w.split("-")) for w in words]
    # the print sets the joining "and" of a joint heading in italic lower case ("Antigone and Ismene")
    out = " ".join(f'<span class="sc">{w}</span>' if w != "and" else "<i>and</i>" for w in words)
    out = out.replace('</span> <span class="sc">', " ")
    return out + (f" {html.escape(extra)}" if extra else "")


def direction(s: str, cls: str) -> str:
    # a line with _..._ runs is set roman with those runs italic; otherwise all italic
    if "_" in s:
        return f'<p class="{cls} mixed">{inline(s, sc=True)}</p>'
    return f'<p class="{cls}">{inline(s, sc=True)}</p>'


def play_body(stem: str, title: str, text: str) -> tuple[str, dict]:
    out = [f'<section class="play" epub:type="chapter" id="{stem}">', f"<h2>{html.escape(title)}</h2>"]
    stats = {"lines": 0, "speeches": 0}
    open_speech = open_group = False

    def close_group():
        nonlocal open_group
        if open_group:
            out.append("</div>")
            open_group = False

    def close_speech():
        nonlocal open_speech
        close_group()
        if open_speech:
            out.append("</div>")
            open_speech = False

    for raw in text.splitlines():
        if raw.startswith(("%%", "@page", "# ")):
            continue
        if not raw.strip():
            close_group()
            continue
        if raw.startswith("## "):
            close_speech()
            out.append(f'<h3>{inline(raw[3:].rstrip("."))}</h3>')
        elif raw.startswith("@scene "):
            close_speech()
            out.append(direction(raw[7:], "scene"))
        elif raw.startswith("@speaker "):
            close_speech()
            out.append(f'<div class="speech"><p class="speaker">{speaker(raw[9:].strip())}</p>')
            open_speech = True
            stats["speeches"] += 1
        elif raw.startswith("@dir "):
            close_group()
            out.append(direction(raw[5:], "dir"))
        elif raw.startswith("@"):
            raise SystemExit(f"{stem}: unknown markup {raw[:40]!r}")
        else:
            if not open_group:
                out.append('<div class="lg">')
                open_group = True
            ind = min((len(raw) - len(raw.lstrip(" "))) // 2, 12)
            cls = f"v i{ind}" if ind else "v"
            out.append(f'<p class="{cls}">{inline(raw.strip(), sc=False)}</p>')
            stats["lines"] += 1
    close_speech()
    out.append("</section>")
    return "\n".join(out), stats


def dedication(stem: str) -> str:
    lines = [l.strip() for l in (TEXT / f"{stem}.txt").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith(("%%", "#"))]
    return ('<section class="dedication" epub:type="dedication">'
            + "".join(f"<p>{inline(l)}</p>" for l in lines) + "</section>")


# ---------------------------------------------------------------------------
# Pages


def xhtml(title: str, body: str, kind: str = "") -> str:
    et = f' epub:type="{kind}"' if kind else ""
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
            'lang="en-GB" xml:lang="en-GB">\n'
            f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title>'
            '<link rel="stylesheet" type="text/css" href="../css/style.css"/></head>\n'
            f"<body{et}>\n{body}\n</body>\n</html>\n")


def title_page() -> str:
    return xhtml(TITLE, (
        '<section class="titlepage" epub:type="titlepage">'
        f'<h1>{TITLE}</h1>'
        '<p class="tp-plays">The Suppliant Maidens · The Persians · The Seven against Thebes · '
        'Prometheus Bound · Agamemnon · Choephoroe · Eumenides</p>'
        '<p class="tp-role">rendered into English verse by</p>'
        '<p class="tp-name">G. M. Cookson</p>'
        '</section>'), "frontmatter")


def note_page(corrections: list[dict]) -> str:
    return xhtml("A Note on the Text", (
        '<section epub:type="preface" id="note"><h2>A Note on the Text</h2>'
        '<p>Geoffrey Montagu Cookson (1867–1951) published his verse translations of Aeschylus in '
        'two volumes: <i>Four Plays of Aeschylus</i> (Oxford: B. H. Blackwell, 1922), containing '
        'the four plays outside the Oresteia, and <i>Agamemnon, Choephoroe, Eumenides</i> (London: '
        'Chapman &amp; Hall, 1924). This edition brings the seven plays together in the order of '
        'those two volumes, and gives each volume its own dedication.</p>'
        '<p>The text follows the first editions, line for line, with their spelling and '
        'punctuation. The 1922 plays were taken from the Wikisource transcription of that edition '
        'and checked against the University of Toronto copy at the Internet Archive; the 1924 '
        'plays were transcribed from the University of Illinois copy at HathiTrust. Every page of '
        'both volumes was proofread against the page images. The first editions do not number the lines, and neither does this one.</p>'
        f'<p>{len(corrections)} obvious misprints have been corrected; they are listed under '
        '<a href="corrections.xhtml">Corrections</a> at the end of the book. Archaic words and '
        'spellings (<i>vaded</i>, <i>vailed</i>, <i>rased</i>, <i>despatch</i>, <i>tenour</i>) '
        'are kept as printed, but the ligatures æ and œ are written out as <i>ae</i> and '
        '<i>oe</i> (Clytaemnestra, Oedipus).</p>'
        '</section>'), "frontmatter")


def part_page(year: int) -> str:
    title, imprint, front = VOLUMES[year]
    return xhtml(title, (
        f'<section class="part" epub:type="part" id="part-{year}">'
        f'<h2 class="part-title"><i>{title}</i></h2><p class="imprint">{imprint}</p>'
        f'{dedication(front)}</section>'), "bodymatter")


def corrections_page(rows: list[dict]) -> str:
    title = {p[0]: p[1] for p in PLAYS}
    items = []
    for r in sorted(rows, key=lambda r: (r["play"], r["page"])):
        frm = r["from"].split("\n")[0].replace("@speaker ", "speaker ")
        to = r["to"].split("\n")[0].replace("@speaker ", "speaker ")
        items.append(f'<li><i>{html.escape(title[r["play"]])}</i>, p. {r["page"]} of the first '
                     f'edition: “{html.escape(frm)}” → “{html.escape(to)}” ({html.escape(r["note"])})</li>')
    return xhtml("Corrections", (
        '<section epub:type="appendix" id="corrections"><h2>Corrections</h2>'
        '<p>Misprints in the first editions corrected in this edition. Page numbers are those of '
        'the 1922 or 1924 volume.</p><ul class="corr">' + "".join(items) + "</ul></section>"),
        "backmatter")


def colophon_page() -> str:
    return xhtml("Colophon", (
        '<section epub:type="colophon" id="colophon"><h2>Colophon</h2>'
        f'<p><i>{TITLE}</i>, rendered into English verse by G. M. Cookson.</p>'
        '<p>Cookson’s translations were first published in 1922 and 1924. They are in the public '
        'domain in the United States, and, Cookson having died in 1951, in the United Kingdom and '
        'the European Union.</p>'
        '<p>Page images: Internet Archive, <i>fourplayssupplia00aescuoft</i> (University of Toronto), '
        'and HathiTrust, <i>uiug.30112045941868</i> (University of Illinois, digitized by Google). '
        'The 1922 text began from the proofread transcription by the volunteers of English '
        'Wikisource.</p>'
        '<p>Found a mistake? Please write to errata@spinchange.com with the play and a line or '
        'two of context. Corrections go into the next release, at '
        'https://spinchange.com/aeschylus-cookson/</p>'
        '<p>Made by Chris Duffy with Claude Code.</p>'
        '<p>Transcribed and proofread against the 1922 and 1924 page images by Claude (Anthropic’s AI), '
        'working in Claude Code; every reported discrepancy was checked against the scan before '
        'correction.</p>'
        '<p>The new material in this edition (the note on the text, the corrections list, this '
        'colophon, the cover and the ebook’s design and markup) is dedicated to the public domain '
        'under the Creative Commons CC0 1.0 Universal Public Domain Dedication: '
        'https://creativecommons.org/publicdomain/zero/1.0/</p>'
        f'<p class="date">Built {TODAY.isoformat()}.</p>'
        '</section>'), "backmatter")


CSS = """\
body { margin: 0 4%; line-height: 1.4; font-family: serif; }
h1, h2, h3 { font-weight: normal; text-align: center; }
h2 { font-size: 1.5em; margin: 2em 0 1em; letter-spacing: 0.04em; }
h3 { font-size: 1.1em; font-style: italic; margin: 1.4em 0 0.6em; }
p { margin: 0; text-indent: 0; }
.sc { font-variant: small-caps; }
section.play, section.part { page-break-before: always; }
p.scene { font-style: italic; margin: 0 1.5em 1.5em; text-align: center; }
p.dir { font-style: italic; margin: 0.4em 0 0.4em 3em; }
p.scene.mixed, p.dir.mixed { font-style: normal; }
div.speech { margin: 0 0 0.9em; }
p.speaker { margin: 0.6em 0 0.2em; text-align: center; letter-spacing: 0.05em; }
div.lg { margin: 0 0 0.6em; }
p.v { padding-left: 1.5em; text-indent: -1.5em; }
""" + "".join(f"p.i{n} {{ margin-left: {n}em; }}\n" for n in range(1, 13)) + """\
section.titlepage { text-align: center; margin-top: 18%; }
section.titlepage h1 { font-size: 2em; margin-bottom: 1em; }
p.tp-plays { font-style: italic; font-size: 0.9em; margin: 0 1.5em 2em; text-align: center; }
p.tp-role { font-size: 0.85em; font-style: italic; text-align: center; }
p.tp-name { font-size: 1.3em; text-align: center; margin-top: 0.3em; }
h2.part-title { margin-top: 25%; }
p.imprint { text-align: center; font-size: 0.85em; margin-bottom: 3em; }
section.dedication p { text-align: center; font-size: 0.9em; margin: 0.3em 0; }
section#note p, section#colophon p, section#corrections p { margin: 0 0 0.8em; text-indent: 0; }
ul.corr { padding-left: 1.2em; } ul.corr li { margin-bottom: 0.4em; }
p.date { font-size: 0.8em; color: #666; }
img.cover { width: 100%; }
"""


def cover_jpeg() -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1600, 2400
    im = Image.new("RGB", (W, H), (38, 30, 26))
    d = ImageDraw.Draw(im)
    gold, pale = (201, 164, 98), (236, 226, 206)
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    f_big = ImageFont.truetype(str(fonts / "georgia.ttf"), 150)
    f_mid = ImageFont.truetype(str(fonts / "georgiai.ttf"), 70)
    f_small = ImageFont.truetype(str(fonts / "georgia.ttf"), 64)
    d.rectangle((70, 70, W - 70, H - 70), outline=gold, width=6)
    d.rectangle((100, 100, W - 100, H - 100), outline=gold, width=2)

    def centre(y, s, f, fill):
        w = d.textbbox((0, 0), s, font=f)[2]
        d.text(((W - w) / 2, y), s, font=f, fill=fill)
    centre(560, "THE SEVEN PLAYS", f_mid, gold)
    centre(700, "of", f_mid, gold)
    centre(860, "AESCHYLUS", f_big, pale)
    d.line((W / 2 - 260, 1120, W / 2 + 260, 1120), fill=gold, width=3)
    for i, s in enumerate(["The Suppliant Maidens", "The Persians", "The Seven against Thebes",
                           "Prometheus Bound", "Agamemnon · Choephoroe · Eumenides"]):
        centre(1200 + i * 95, s, ImageFont.truetype(str(fonts / "georgiai.ttf"), 54), pale)
    centre(1820, "rendered into English verse by", f_mid, gold)
    centre(1930, "G. M. COOKSON", f_small, pale)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Package


def build() -> Path:
    corrections = load_corrections()
    pages: list[tuple[str, str, str, bool]] = []  # file, nav title, xhtml, in toc
    pages.append(("cover.xhtml", "Cover", xhtml(TITLE, '<section epub:type="cover"><img class="cover" '
                  'src="../images/cover.jpg" alt="Cover"/></section>'), False))
    pages.append(("titlepage.xhtml", "Title Page", title_page(), True))
    pages.append(("note.xhtml", "A Note on the Text", note_page(corrections), True))
    totals = {"lines": 0, "speeches": 0}
    for year in (1922, 1924):
        pages.append((f"part-{year}.xhtml", VOLUMES[year][0] + f" ({year})", part_page(year), True))
        for stem, title, vol in PLAYS:
            if vol != year:
                continue
            text = (TEXT / f"{stem}.txt").read_text(encoding="utf-8")
            if "%% FLAG" in text:
                raise SystemExit(f"{stem}: unresolved %% FLAG lines; clear them first")
            body, st = play_body(stem, title, modernize(apply_corrections(stem, text, corrections)))
            for k in totals:
                totals[k] += st[k]
            pages.append((f"{stem}.xhtml", title, xhtml(title, body, "bodymatter"), True))
    pages.append(("corrections.xhtml", "Corrections", corrections_page(corrections), True))
    pages.append(("colophon.xhtml", "Colophon", colophon_page(), True))

    def toc_items() -> str:
        out, in_part = [], False
        for f, t, _, toc in pages:
            if not toc:
                continue
            if f.startswith("part-"):
                if in_part:
                    out.append("</ol></li>")
                out.append(f'<li><a href="text/{f}">{html.escape(t)}</a><ol>')
                in_part = True
            elif f[:2].isdigit():
                out.append(f'<li><a href="text/{f}">{html.escape(t)}</a></li>')
            else:
                if in_part:
                    out.append("</ol></li>")
                    in_part = False
                out.append(f'<li><a href="text/{f}">{html.escape(t)}</a></li>')
        if in_part:
            out.append("</ol></li>")
        return "\n".join(out)

    nav = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
           '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
           'lang="en-GB" xml:lang="en-GB"><head><meta charset="utf-8"/><title>Contents</title>'
           '<link rel="stylesheet" type="text/css" href="css/style.css"/></head><body>\n'
           f'<nav epub:type="toc" id="toc"><h2>Contents</h2><ol>\n{toc_items()}\n</ol></nav>\n'
           '<nav epub:type="landmarks" hidden=""><ol>'
           '<li><a epub:type="cover" href="text/cover.xhtml">Cover</a></li>'
           '<li><a epub:type="titlepage" href="text/titlepage.xhtml">Title Page</a></li>'
           '<li><a epub:type="bodymatter" href="text/part-1922.xhtml">The Plays</a></li>'
           '</ol></nav></body></html>\n')
    ncx_pts = "\n".join(
        f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{html.escape(t)}</text></navLabel>'
        f'<content src="text/{f}"/></navPoint>' for i, (f, t, _, _) in enumerate(pages, 1))
    ncx = ('<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" '
           f'version="2005-1"><head><meta name="dtb:uid" content="{BOOK_ID}"/></head>'
           f'<docTitle><text>{TITLE}</text></docTitle><navMap>\n{ncx_pts}\n</navMap></ncx>\n')
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                '<item id="css" href="css/style.css" media-type="text/css"/>',
                '<item id="cover" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>']
    spine = []
    for i, (f, _, _, _) in enumerate(pages):
        manifest.append(f'<item id="x{i}" href="text/{f}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="x{i}"/>')
    modified = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="en-GB">\n'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
           f'<dc:identifier id="uid">{BOOK_ID}</dc:identifier>\n<dc:title>{TITLE}</dc:title>\n'
           '<dc:creator id="aut">Aeschylus</dc:creator>\n'
           '<meta refines="#aut" property="role" scheme="marc:relators">aut</meta>\n'
           '<meta refines="#aut" property="file-as">Aeschylus</meta>\n'
           '<dc:contributor id="trl">G. M. Cookson</dc:contributor>\n'
           '<meta refines="#trl" property="role" scheme="marc:relators">trl</meta>\n'
           '<meta refines="#trl" property="file-as">Cookson, G. M.</meta>\n'
           '<dc:language>en-GB</dc:language>\n'
           f'<dc:description>{html.escape(SUBTITLE)}. The seven surviving tragedies, from the first editions of 1922 and 1924.</dc:description>\n'
           '<dc:subject>Greek drama (Tragedy) -- Translations into English</dc:subject>\n'
           '<dc:rights>The translation is in the public domain. The new material in this edition is dedicated to the public domain under CC0 1.0 Universal.</dc:rights>\n'
           f'<meta property="dcterms:modified">{modified}</meta>\n'
           '<meta name="cover" content="cover"/>\n'
           '</metadata>\n<manifest>\n' + "\n".join(manifest) + '\n</manifest>\n<spine toc="ncx">\n'
           + "\n".join(spine) + "\n</spine>\n</package>\n")

    BUILD.mkdir(exist_ok=True)
    out = BUILD / f"{NAME}.epub"
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        d = zipfile.ZIP_DEFLATED
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0" encoding="utf-8"?>\n<container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="EPUB/content.opf" media-type="application/oebps-package+xml"/>'
                   '</rootfiles></container>\n', compress_type=d)
        z.writestr("EPUB/content.opf", opf, compress_type=d)
        z.writestr("EPUB/nav.xhtml", nav, compress_type=d)
        z.writestr("EPUB/toc.ncx", ncx, compress_type=d)
        z.writestr("EPUB/css/style.css", CSS, compress_type=d)
        z.writestr("EPUB/images/cover.jpg", cover_jpeg(), compress_type=d)
        for f, _, page, _ in pages:
            z.writestr(f"EPUB/text/{f}", page, compress_type=d)
    print(f"{out.relative_to(ROOT)}: {len(pages)} documents, {totals['lines']:,} verse lines, "
          f"{totals['speeches']:,} speeches, {len(corrections)} corrections, {out.stat().st_size // 1024:,} KB")
    return out


def main() -> int:
    epub = build()
    if EPUBCHECK and Path(EPUBCHECK).exists() and shutil.which("java"):
        res = subprocess.run(["java", "-jar", EPUBCHECK, "-q", str(epub)], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
        print("epubcheck:", "clean" if res.returncode == 0 else "FAILED")
        if res.returncode:
            sys.stderr.write(res.stdout + res.stderr)
            return 1
    else:
        print("epubcheck: not found, skipped")
    sys.path.insert(0, str(Path(__file__).parent))
    from kepub import main as kepubify
    kepubify(str(epub), str(BUILD / f"{NAME}.kepub.epub"))
    conv = shutil.which("ebook-convert")
    if conv:
        azw3 = BUILD / f"{NAME}.azw3"
        res = subprocess.run([conv, str(epub), str(azw3)], capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        if res.returncode:
            sys.stderr.write(res.stderr[-2000:])
            return 1
        print(f"{azw3.relative_to(ROOT)}: {azw3.stat().st_size // 1024:,} KB")
    else:
        print("ebook-convert not found: AZW3 skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
