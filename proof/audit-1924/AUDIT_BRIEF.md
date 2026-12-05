# Audit brief: Cookson 1922 Aeschylus, transcription vs scan

You are auditing the transcription of an ebook of G. M. Cookson's 1922 Aeschylus translation against
scans of the printed book. This is a READ-ONLY audit: do not edit any file except your one results file.

Read first: D:\bindery\private\aeschylus_plays_g-m-cookson\CONVENTIONS.md (markup: @page, @speaker,
@dir, @scene, _italic_, 2 spaces of leading indent per em, blank line = stanza/paragraph break,
%% comments are editorial and not part of the print).

Your group file (named in your task) is tab-separated: play, printed page, transcription file, scan image.
For EACH page: open the scan PNG with the Read tool and compare it with the transcription file, line by
line, word by word and mark by mark. Read slowly; do not skim. A sample audit of this text found real
errors on 1 page in 4, of exactly these kinds: a stray colon ("While: all"), a comma where the print has
a full stop, a stray apostrophe ("To' strip"), a letter misread ("integritv"), a deeply indented line
given no indent, and a turnover printed on two lines left unjoined. Expect to find similar things.
The full audit then found more: misread words ("gnashes" for "gashes", "inimitably" for "illimitably",
"comings" for "coming"), split contractions ("should’ st"), and especially MISSING ACCENTS: the print
marks a sounded -ed with an acute accent (wingéd, walléd, arméd, veiléd, feignéd), and the transcription
often has plain "winged". Look at every word ending in -ed for an accent mark.

Check: every word and spelling (archaic or odd spellings must match the print, not modern usage);
punctuation (commas, semicolons, colons, full stops, dashes, apostrophes, quotation marks, ! and ?);
hyphenation of compounds; capitalisation; italics; speaker headings and stage directions; missing or
extra lines; stanza breaks; and indentation, relatively: a line indented in the scan and not in the
text or the other way round, or clearly at a different depth from its neighbours.

Turnovers: when a verse line is too long for the page the print continues it on the next line, indented,
often starting lower case (e.g. "Death to the braggart! Fall, thunder, and stay him!" / "    ere with
leaping he come"). The conventions say a turnover is joined back into one line; report an unjoined one
as kind `turnover`. Do not confuse it with a genuinely short indented verse line.

Ignore: the running head and page number at the top of the scan; straight vs curly quotes; small caps vs
capitals; italic "and" inside joint speaker headings; the exact number of indent spaces when the relative
pattern matches; the print's space before ; : ? ! (the text closes it up on purpose); a line in the text
that continues from or onto the previous/next page.

Use the confidence column honestly. If a spot in the scan is unreadable, say so (kind other, confidence low).
Specks and broken type exist in the scan: a mark that is plainly a speck is not punctuation.

Results file: C:\Users\executor\AppData\Local\Temp\claude\s\861553300101\scratchpad\full-results\<group>.tsv
Header: `play	page	line_in_text	text_reading	scan_reading	kind	confidence`
kind: word, punctuation, italics, indent, stanza-break, turnover, line-missing, line-extra, speaker,
direction, other. confidence: high/medium/low. text_reading and scan_reading quote the whole line (or
enough of it to find it uniquely). Add one row `play	page	-	-	-	clean	high` for each page with no
differences, so every page appears at least once.

Final reply: pages checked and number of differences by kind, under 80 words.
