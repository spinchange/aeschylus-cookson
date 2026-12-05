"""Apply the scan-verified fixes from the strict 1924 audit to text/."""
import re
from pathlib import Path

TEXT = Path(r"D:\bindery\private\aeschylus_plays_g-m-cookson\text")

# 1. Eumenides stichomythia (pp. 127, 136, 137): a turnover printed as a second, lower-case line.
p = TEXT / "07-eumenides.txt"
lines, out, page, joined = p.read_text(encoding="utf-8").split("\n"), [], None, 0
for ln in lines:
    m = re.match(r"@page (\d+)$", ln)
    if m:
        page = int(m.group(1))
    if page in (127, 136, 137) and re.match(r"[a-z]", ln) and out and out[-1].strip() \
            and not out[-1].startswith(("@", "%%")):
        out[-1] += " " + ln
        joined += 1
        continue
    out.append(ln)
s = "\n".join(out)
old = "\n_(To Athena)_ Call the case;"
assert s.count(old) == 1
s = s.replace(old, "\n                _(To Athena)_ Call the case;")
p.write_text(s, encoding="utf-8", newline="\n")
print("eumenides: joined", joined)

# 2. Choephoroe.
p = TEXT / "06-choephoroe.txt"
s = p.read_text(encoding="utf-8")
for old, new in [
    ("of one slaughterous sword Hangs Doom and Death\n", "of one slaughterous sword\n    Hangs Doom and Death\n"),
    ("But not\u2014God help us for the helpless dead!", "But not\u2014God help us\u2014for the helpless dead!"),
    ("@speaker ELECTRA\n  Oh, well admonished!", "@speaker ELECTRA\nOh, well admonished!"),
    ("@speaker ELECTRA\n  Doomster or doom", "@speaker ELECTRA\nDoomster or doom"),
]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("choephoroe: 4 fixes")
