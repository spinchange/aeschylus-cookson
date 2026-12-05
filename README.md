# The Seven Plays of Aeschylus, translated by G. M. Cookson

A clean ebook edition of G. M. Cookson's English verse translations of all seven surviving plays of
Aeschylus: *The Suppliant Maidens*, *The Persians*, *The Seven against Thebes*, *Prometheus Bound*,
*Agamemnon*, *Choephoroe* and *Eumenides*.

**Download:** [spinchange.com/aeschylus-cookson](https://spinchange.com/aeschylus-cookson/), or the
[latest release](https://github.com/spinchange/aeschylus-cookson/releases/latest): EPUB, Kobo KEPUB and
Kindle AZW3.

## Sources

The text follows the first editions:

- *Four Plays of Aeschylus* (Oxford: B. H. Blackwell, 1922): the first four plays. Scan:
  Internet Archive [`fourplayssupplia00aescuoft`](https://archive.org/details/fourplayssupplia00aescuoft).
  The transcription began from the proofread text on [English Wikisource](https://en.wikisource.org/).
- *Agamemnon, Choephoroe, Eumenides* (London: Chapman & Hall, 1924): the Oresteia. Scan: HathiTrust
  [`uiug.30112045941868`](https://hdl.handle.net/2027/uiug.30112045941868).

Every page of both volumes was proofread against the scans. Obvious misprints in the first editions are
corrected at build time from `corrections.tsv`, and each correction is listed in the book. The text
files themselves keep what was printed. Later reprints (Everyman's Library, 1956 onward) were not used.

Found a mistake? Write to errata@spinchange.com, or open an issue here.

## Layout

- `text/`: the edited text, one file per play, in the light markup described in `CONVENTIONS.md`.
  This is the canonical text.
- `corrections.tsv`: misprints corrected in the ebook.
- `tools/build.py`: builds `build/aeschylus-cookson.epub`, then the KEPUB (`tools/kepub.py`) and the
  AZW3 (Calibre's `ebook-convert`, if installed).
- `raw/`, `proof/`, `PROOFING.md`: the conversion and proofreading record, including the audit
  reports in `proof/audit-1922/` and `proof/audit-1924/`. Some files refer to local scan paths that are
  not part of this repository.

To build: `python tools/build.py` (Python 3.10+ with Pillow). Set `EPUBCHECK` to the path of
`epubcheck.jar` to validate the EPUB.

## Credits and licence

Made by Chris Duffy with Claude Code.

Transcribed and proofread against the 1922 and 1924 page images by Claude (Anthropic's AI), working in
Claude Code; every reported discrepancy was checked against the scan before correction.

Cookson's translations (1922 and 1924) are in the public domain. Everything new in this repository,
including the edited text, markup, notes, corrections, tools and ebook design, is dedicated to the
public domain under [CC0 1.0 Universal](LICENSE).
