"""Book-wide checks on proof/ (or text/): patterns the converters were known to get wrong."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
base = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "proof")
CHECKS = [
    ("flag left", re.compile(r"^%% FLAG")),
    ("opening quote after a letter (wrong-way ‘)", re.compile(r"[A-Za-zæ.,;:!?]‘(?![A-Za-z])")),
    ("closing ’ at word start before a letter, not elision", re.compile(r"(?:^|\s)’(?!(?:tis|twas|twere|twill|t|s|neath|mid|mong|gainst|scape|ell|em|Tis|Twas|Twere|Twill|T|Neath|Mid|Mong|Gainst|Fore|fore|sdeigned|o|n|d)\b)[A-Za-z]")),
    ("hyphen + space mid-line", re.compile(r"\w- \w")),
    ("double hyphen", re.compile(r"--")),
    ("space before ; : ? !", re.compile(r"\s[;:?!]")),
    ("comma/word glued", re.compile(r"[a-z],[A-Za-z]")),
    ("two words glued (lowerUpper)", re.compile(r"[a-z][A-Z][a-z]")),
    ("double space inside text", re.compile(r"\S  +\S")),
    ("empty @speaker", re.compile(r"^@speaker\s*$")),
    ("trailing space", re.compile(r"[ \t]$")),
    ("indent capped note", re.compile(r"indent capped")),
]
hits = {}
for f in sorted(base.rglob("*.txt")):
    if "log" in f.parts: continue
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        for name, rx in CHECKS:
            if rx.search(line) and not (name.startswith("two words") and line.startswith(("@", "%%", "#"))):
                hits.setdefault(name, []).append(f"{f.relative_to(base)}:{i}: {line.strip()[:90]}")
for name, rows in hits.items():
    print(f"== {name}: {len(rows)}")
    for r in rows[:12]: print("   ", r)
