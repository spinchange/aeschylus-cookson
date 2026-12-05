"""Make a Kobo KEPUB from the finished EPUB.

usage: python tools/kepub.py epub-build/de-rerum-natura.epub epub-build/de-rerum-natura.kepub.epub
(copied from the Berkshire Historian project; called by tools/build_epub.py)

Does what kepubify does, and nothing else: wraps each sentence of body text in
<span class="koboSpan" id="kobo.P.S"> (P = block number, S = segment) and wraps the
body content in Kobo's book-columns / book-inner divs. Markup, CSS, ids and links are
left untouched. Text inside links (note refs, index links, nav) is not split.
"""
import re
import sys
import zipfile

BLOCKS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "dt", "dd", "td", "th",
          "figcaption", "blockquote", "div", "caption"}
NOWRAP = {"a", "script", "style", "svg", "title", "head", "sup"}
TOKEN = re.compile(r"(<!--.*?-->|<[^>]+>)", re.S)
TAGNAME = re.compile(r"</?\s*([A-Za-z][\w:.-]*)")
# sentence boundary: terminal punctuation, optional closing quotes/brackets, then space
SENT = re.compile(r"(?<=[.!?:;])([\"'”’)\]]*)(\s+)")
SKIP_FILES = ("nav.xhtml", "cover.xhtml")


def split_sentences(text):
    parts, last = [], 0
    for m in SENT.finditer(text):
        end = m.end()
        parts.append(text[last:end])
        last = end
    parts.append(text[last:])
    return [p for p in parts if p]


def kobofy(xhtml):
    head, sep, rest = xhtml.partition("<body")
    if not sep:
        return xhtml
    btag_end = rest.index(">") + 1
    body_open, inner = sep + rest[:btag_end], rest[btag_end:]
    inner, close, tail = inner.rpartition("</body>")
    out, stack = [], []
    para, seg = 0, 0
    for tok in TOKEN.split(inner):
        if not tok:
            continue
        if tok.startswith("<"):
            out.append(tok)
            if tok.startswith("<!--") or tok.startswith("<?"):
                continue
            m = TAGNAME.match(tok)
            if not m:
                continue
            name = m.group(1).lower()
            if tok.startswith("</"):
                if name in stack:
                    while stack and stack.pop() != name:
                        pass
            elif not tok.endswith("/>"):
                stack.append(name)
                if name in BLOCKS:
                    para += 1
                    seg = 0
            continue
        if not tok.strip() or any(s in NOWRAP for s in stack):
            out.append(tok)
            continue
        if para == 0:
            para = 1
        for piece in split_sentences(tok):
            if not piece.strip():
                out.append(piece)
                continue
            seg += 1
            out.append(f'<span class="koboSpan" id="kobo.{para}.{seg}">{piece}</span>')
    body = "".join(out)
    return (head + body_open + '<div id="book-columns"><div id="book-inner">'
            + body + "</div></div>" + close + tail)


def main(src, dst):
    n = 0
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename.endswith(".xhtml") and not info.filename.endswith(SKIP_FILES):
                data = kobofy(data.decode("utf-8")).encode("utf-8")
                n += 1
            ctype = zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED
            zout.writestr(info.filename, data, compress_type=ctype)
    print(f"ok: {n} content files kobofied -> {dst}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
