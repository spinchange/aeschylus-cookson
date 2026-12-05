# Proofing a batch of pages against the scan

Read `CONVENTIONS.md` first: it defines the markup. This file is the procedure.

## Where things are

- Page files: `proof/<NN-play>/pNNN.txt`, NNN = printed page number. Each file holds that page's
  text from its `@page NNN` line to the end of the page. Edit them in place. Touch ONLY the pages
  in your batch.
- Page images (150 dpi PNG; open with the Read tool):
  - 1922 volume (plays 01-04): `D:\bindery\sources\aeschylus_plays_g-m-cookson\1922-blackwell\pages\p-XXX.png`, XXX = printed page + 12 (printed p. 1 = p-013.png).
  - 1924 volume (plays 05-07): `D:\bindery\sources\aeschylus_plays_g-m-cookson\1924-chapman-hall\pages\p-XXX.png`, XXX = printed page + 9 (printed p. 3 = p-012.png). If the page number at the top of the image does not match, look one image either side.
- The image is the authority. Never take wording from the 1970 Everyman text.

## For every page in your batch

1. Open the image and the page file side by side. Read every line of the image against the file.
2. Fix, so the file matches the print:
   - words, spelling, punctuation, capitals (keep the edition's own spelling and misprints; a
     plain misprint stays, with a `%% ` comment saying so);
   - lines: one printed verse line per file line. A turnover (the indented tail of a line too long
     for the measure, usually set flush right or deeply indented and starting lower-case) is joined
     to its line. A short indented lyric line is NOT a turnover: keep it as its own line;
   - indentation: 2 spaces per em, relative to the normal verse margin of that page. Only
     distinguish levels the print clearly distinguishes (usually 0, 2-4, 6-8 spaces);
   - speakers: a `@speaker` line wherever the print starts a new speech, with the name in full
     capitals. The 1924 volume prints abbreviations at the left of the first line (`Cho.`, `Clyt.`,
     `Ag.`): expand them (CHORUS, CLYTAEMNESTRA, AGAMEMNON...). Where the print gives numbers to
     single members of the chorus (`1.`, `2.` ...), write `@speaker CHORUS (1)` etc. Remove any
     `@speaker` line the print does not justify (the converter sometimes mistook an opening quote
     or a stray mark for a numbered speaker);
   - stage directions: `@dir [...]` on its own line when the print sets it on its own line;
     `_[...]_` inline when it stands within or after a verse line. Keep brackets exactly as printed;
   - italics: `_..._` for every italic run you can see (stage directions, titles, emphasis);
   - `@scene` lines as printed;
   - curly quotes and apostrophes (’ ‘ “ ”), em dashes as printed, no space before `; : ? !`.
3. Resolve every `%% FLAG` line on the page: decide from the image, correct the line above it if
   needed, and delete the FLAG line. If the image really cannot decide it, leave the FLAG and add
   one sentence saying why.
4. Do not reformat anything else, do not add or remove blank lines except to match speech/stanza
   breaks in the print, and keep the `@page` line first in the file.

## Log

Append one row per change to `proof/log/<batch>.tsv` (tab-separated, create it with a header row):
`play	page	before	after	reason` where reason is one of `ocr`, `layout`, `speaker`, `italic`,
`direction`, `flag-resolved`, `flag-kept`, `other`. Line-level only; for a pure indentation change
give the line in both columns with the reason `layout`.

## Report

Under 200 words: pages done, changes by reason, flags resolved/kept (list the kept ones), and
anything systematic the editor should fix across the whole book (a converter habit you corrected
many times, a convention that did not fit the print).
