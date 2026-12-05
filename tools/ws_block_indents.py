#!/usr/bin/env python3
"""Restore block indents the Wikisource converter dropped (1922 plays only).

Wikisource sets an indented stanza as <div style="margin-left:Nem"> ... </div>; ws_convert.py
kept only the per-line {{gap}} indents. This adds 2*N spaces to each line of such a block in
text/0[1-4]-*.txt, finding the line by its words within the same printed page. Run once;
it records what it did in proof/log/block-indents.tsv and refuses to run twice.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WS = Path(r"D:\bindery\sources\aeschylus_plays_g-m-cookson\wikisource\pages")
LOG = ROOT / "proof" / "log" / "block-indents.tsv"
PLAYS = sorted((ROOT / "text").glob("0[1-4]-*.txt"))
DIV = re.compile(r'<div style="margin-left:(\d+)em"\s*>(.*?)</div>', re.S)


def norm(s: str) -> str:
    s = re.sub(r"\{\{gap\|[^}]*\}\}", "", s)
    s = re.sub(r"\{\{sic\}\}|<[^>]+>|''+|\{\{[^|}]*\|([^}]*)\}\}", r"\1", s)
    return re.sub(r"[^a-z]", "", s.lower())


def main() -> None:
    if LOG.exists():
        raise SystemExit("already applied (see proof/log/block-indents.tsv)")
    blocks: dict[int, list[tuple[int, str]]] = {}   # printed page -> [(em, norm line)]
    for f in sorted(WS.glob("*.wiki")):
        page = int(f.stem) - 12
        for m in DIV.finditer(f.read_text(encoding="utf-8")):
            em = int(m.group(1))
            for ln in re.split(r"<br\s*/?>|\n", m.group(2)):
                n = norm(ln)
                if n:
                    blocks.setdefault(page, []).append((em, n))
    log, missing = ["play\tpage\tem\tline"], []
    for play in PLAYS:
        lines = play.read_text(encoding="utf-8").split("\n")
        page = 0
        index: dict[int, list[int]] = {}
        for i, ln in enumerate(lines):
            m = re.match(r"@page (\d+)$", ln)
            if m:
                page = int(m.group(1))
            elif ln.strip() and not ln.startswith(("@", "%%", "#")):
                index.setdefault(page, []).append(i)
        for pg, items in blocks.items():
            if pg not in index:
                continue
            used = set()
            for em, n in items:
                hit = next((i for i in index[pg] if i not in used and norm(lines[i]) == n), None)
                if hit is None:
                    missing.append(f"{play.stem} p.{pg}: {n[:50]}")
                    continue
                used.add(hit)
                lines[hit] = " " * (2 * em) + lines[hit]
                log.append(f"{play.stem}\t{pg}\t{em}\t{lines[hit].strip()}")
        play.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    LOG.write_text("\n".join(log) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(log) - 1} lines indented")
    # a block line not found in a 1922 play is expected only for pages outside the plays
    for m in missing:
        print("not found:", m)


if __name__ == "__main__":
    main()
