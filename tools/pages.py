#!/usr/bin/env python3
"""Split raw/ play files into one file per printed page for proofing, and join them back.

    python tools/pages.py split     raw/NN-*.txt -> proof/NN-slug/pNNN.txt (refuses to overwrite)
    python tools/pages.py join      proof/NN-slug/pNNN.txt -> text/NN-slug.txt

A page file holds everything from its `@page N` line up to (not including) the next one; the
lines before the first `@page` (the `# title` line) go to p000.txt. Proofreaders edit page
files in place, so several can work at once without touching each other's pages.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, PROOF, TEXT = ROOT / "raw", ROOT / "proof", ROOT / "text"
PLAYS = sorted(p for p in RAW.glob("0[1-7]-*.txt"))


def split() -> None:
    for play in PLAYS:
        out = PROOF / play.stem
        if out.exists():
            sys.exit(f"{out} exists: refusing to overwrite proofed pages")
        out.mkdir(parents=True)
        page, buf = 0, []
        for line in play.read_text(encoding="utf-8").splitlines():
            m = re.match(r"@page (\d+)$", line)
            if m:
                (out / f"p{page:03d}.txt").write_text("\n".join(buf) + "\n", encoding="utf-8", newline="\n")
                page, buf = int(m.group(1)), []
            buf.append(line)
        (out / f"p{page:03d}.txt").write_text("\n".join(buf) + "\n", encoding="utf-8", newline="\n")
        print(f"{play.stem}: {len(list(out.glob('p*.txt')))} page files")


def join() -> None:
    if TEXT.exists() and any(TEXT.glob('0[1-7]-*.txt')) and '--force' not in sys.argv:
        sys.exit('text/ exists and is canonical (block indents and fixes were applied there); '
                 'joining would overwrite it. Use --force only on purpose.')
    TEXT.mkdir(exist_ok=True)
    for d in sorted(p for p in PROOF.iterdir() if p.is_dir() and p.name != "log"):
        parts = [f.read_text(encoding="utf-8").rstrip("\n") for f in sorted(d.glob("p*.txt"))]
        text = "\n".join(parts) + "\n"
        flags = sum(1 for l in text.splitlines() if l.startswith("%% FLAG"))
        (TEXT / f"{d.name}.txt").write_text(text, encoding="utf-8", newline="\n")
        print(f"{d.name}: {len(parts)} pages, {flags} flags left")


if __name__ == "__main__":
    {"split": split, "join": join}[sys.argv[1]]()
