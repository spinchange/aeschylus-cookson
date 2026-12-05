# Conventions for the text layer

The book is built from `text/`, one plain-text file per play (plus front matter). `text/` is the
canonical, proofed layer: once a file has been proofread, fix it by hand, never by re-running a
converter over it. Converters write to `raw/`; a file is copied to `text/` when its proof batch is done.

Sources and rights: `D:\bindery\sources\aeschylus_plays_g-m-cookson\SOURCES.md`. The 1920s scans
are the authority. The Everyman 1970 text is a witness for finding errors, never a source of text.

## Files

```
text/00-front.txt            dedication(s) and any preface or note by Cookson in the 1920s volumes
text/01-suppliant-maidens.txt   1922 vol.
text/02-persians.txt            1922
text/03-seven-against-thebes.txt 1922
text/04-prometheus-bound.txt    1922
text/05-agamemnon.txt           1924 vol. (any trilogy preface by Cookson goes in front of it, see below)
text/06-choephoroe.txt          1924
text/07-eumenides.txt           1924
```

Order follows the two volumes: the 1922 four plays, then the 1924 trilogy.

## Markup (one line of source = one line of file, UTF-8, LF)

| Line starts with | Meaning |
|---|---|
| `# ` | Play title as printed (e.g. `# THE SUPPLIANT MAIDENS`). First line of the file. |
| `## ` | A heading inside a file: a preface title, `PERSONS OF THE DRAMA` / `CHARACTERS` as printed, a trilogy heading. |
| `@persons` | Starts the cast list; each following line is one entry, verbatim, until a blank line. |
| `@scene ` | A scene line as printed (`@scene Argos: The Atreidae's Palace.`). Also used for a mid-play scene change. |
| `@speaker ` | Speaker label, **spelled out in full in capitals** (`@speaker CHORUS`, `@speaker CLYTAEMNESTRA`, `@speaker SEMI-CHORUS`). The 1924 volume abbreviates (`Cho.`, `Ca.`); expand from that play's cast list. Keep a qualifier the print gives (`@speaker CHORUS (Strophe)` only if printed). |
| `@dir ` | A stage direction standing on its own line(s), text as printed without the square brackets' typography normalised: keep `[ ... ]` exactly as printed, including an unclosed `[`. Rendered italic. |
| `@page N` | Source page marker: N = the printed page number of the edition; put it on its own line where the page begins (between lines, never mid-line). Required, for proofing. |
| `@note ` | A footnote by Cookson: `@note <marker> <text>`, placed after the line that carries the marker; the marker in the verse is written `[^marker]`. |
| `%% ` | Producer's comment, never printed (e.g. `%% scan unclear: "holp" or "help"`). |
| (blank line) | Break between speeches or between stanzas/verse paragraphs inside a speech. |
| anything else | A line of verse (or prose), exactly one printed line per file line. A verse line that the print had to turn over (a turnover, indented continuation of one long line) is joined back into one line. |

Indentation of verse: leading spaces, **2 spaces per em** of indent as printed (Wikisource `{{gap|1em}}` → 2 spaces, `{{gap|2em}}` → 4). Estimate from the scan where there is no Wikisource text; only distinguish levels that are clearly different.

Inline:
- `_italic_` for italics (stage directions inside a verse line, e.g. `_[To the CHORUS.]_`, titles, emphasis).
- Names in small capitals inside a stage direction: write them in capitals (`[DANAUS climbs the hill.]`). The build sets them as small caps.
- Typography: curly quotes and apostrophes (’ “ ” ‘), em dash `—` unspaced as printed, `æ`/`Æ` kept where the edition prints them. Close up the space the print puts before `; : ? !` (French spacing is not kept). Ellipses as `...` → `…` only if printed as such.
- Do not modernise spelling, do not correct Cookson. If the print has a misprint, keep it and add a `%%` comment; the editor decides.

## Proof flags

Converters and proofreaders mark anything uncertain with a `%% FLAG:` comment on its own line
directly after the line concerned, saying what and why (`%% FLAG: OCR "wiil" -> "will"? p. 41`).
The editor clears flags; the build refuses to run while any `%% FLAG` remains.
