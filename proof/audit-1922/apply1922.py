"""Apply the scan-verified fixes from the full 1922 audit to text/, each scoped to its printed page."""
import re
from pathlib import Path

TEXT = Path(r"D:\bindery\private\aeschylus_plays_g-m-cookson\text")
S, M, P = "01-suppliant-maidens", "02-persians", "03-seven-against-thebes"
PB = "04-prometheus-bound"
FIXES = [
    (S, 13, "his fanned and serpent", "his fanged and serpent"),
    (S, 13, "the son she bare,", "the son she bare."),
    (S, 26, "understand\u2019 st", "understand\u2019st"),
    (S, 27, "of your comings all", "of your coming all"),
    (S, 30, "with the oar-blade, spurred\n", "with the oar-blade, spurred:\n"),
    (S, 32, "\n      The wing\u00e9d herdsman", "\n        The wing\u00e9d herdsman"),
    (S, 32, "constraint from, all", "constraint from all"),
    (S, 32, "divinely mild,", "divinely mild."),
    (S, 39, "Let them! be slow", "Let them be slow"),
    (S, 40, "[He descends from the hill.", "[He descends from the hill"),
    (S, 40, "fortune me.\n    Oh, when the goal", "fortune me.\n\n    Oh, when the goal"),
    (S, 42, "preacheth from, these", "preacheth from these"),
    (S, 45, "Fleeing-,", "Fleeing,"),
    (S, 57, "should\u2019 st", "should\u2019st"),
    (M, 67, "To\u2019 send good luck", "To send good luck"),
    (M, 75, "the \u2019ell-turned thole", "the well-turned thole"),
    (M, 76, "resolutely goings into", "resolutely going into"),
    (M, 84, "And wreathed blossoms", "And wreath\u00e9d blossoms"),
    (M, 87, "With veiled eyes", "With veil\u00e9d eyes"),
    (M, 87, "were passed. And now", "were passed And now"),
    (M, 108, "dumb and mute.", "dumb and mute,"),
    (P, 110, "thick-burgeoning.", "thick-burgeoning,"),
    (P, 120, "this armed multitude", "this arm\u00e9d multitude"),
    (P, 122, "Speak\u2019 st", "Speak\u2019st"),
    (P, 125, "the walled town", "the wall\u00e9d town"),
    (P, 126, "The fenced bulwark", "The fenc\u00e9d bulwark"),
    (P, 126, "her bewailed griefs", "her bewail\u00e9d griefs"),
    (P, 136, "the prophet spake.", "the prophet spake,"),
    (P, 136, "Antagonists: as wise", "Antagonists as wise"),
    (P, 137, "Just, valiant. God-fearing", "Just, valiant, God-fearing"),
    (P, 141, "thou battiest", "thou battlest"),
    (P, 144, "Erinys fed.", "Erinys fed,"),
    (P, 149, "With, speed", "With speed"),
    (P, 150, "From feigned grief", "From feign\u00e9d grief"),
    (P, 150, "these gnashes drip", "these gashes drip"),
    (P, 152, "the pledge was graced\n", "the pledge was graced;\n"),
    (P, 153, "trophy at the gate.", "trophy at the gate,"),
    (P, 156, "know\u2019 St", "know\u2019st"),
    (PB, 168, "my winged chariot", "my wing\u00e9d chariot"),
    (PB, 169, "the linked adamant", "the link\u00e9d adamant"),
    (PB, 169, "inimitably vast", "illimitably vast"),
    (PB, 180, "who\u2019 dwell", "who dwell"),
    (PB, 183, "windings path", "winding path"),
    (PB, 200, "past belief \u2014", "past belief\u2014"),
    (PB, 203, "let him, secure", "let him secure"),
    (PB, 203, "trust in, airy", "trust in airy"),
    (PB, 209, "@speaker HERMES\nPatience!", "@speaker HERMES\n                Patience!"),
    (PB, 209, "The winged hound", "The wing\u00e9d hound"),
]

files = {}
for play, page, old, new in FIXES:
    s = files.setdefault(play, (TEXT / f"{play}.txt").read_text(encoding="utf-8"))
    a = re.search(rf"^@page {page}$", s, re.M).start()
    nxt = re.search(r"^@page \d+$", s[a + 1:], re.M)
    b = a + 1 + nxt.start() if nxt else len(s)
    block = s[a:b]
    assert block.count(old) == 1, (play, page, old, block.count(old))
    files[play] = s[:a] + block.replace(old, new) + s[b:]
for play, s in files.items():
    (TEXT / f"{play}.txt").write_text(s, encoding="utf-8", newline="\n")
print(len(FIXES), "fixes applied")
