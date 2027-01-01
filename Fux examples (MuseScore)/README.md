# Musical examples from Fux, *The Study of Counterpoint* (ed. Alfred Mann)

All numbered examples of the book as MuseScore 4 files, one file per figure, in a
folder per chapter, plus the small examples in the footnotes. Fig. 3 and the second
example in the footnote on p. 130 are not in the scan; they come from photos of the
printed book.

## Playing

- Sound: church organ, 80 half notes per minute. Each staff is a separate instrument,
  so a voice can be muted or soloed in MuseScore's mixer.
- "c.f." marks the cantus firmus, as in the book. "Voice 1" etc. are only there for the mixer.

## Differences from the printed page

- Only the modern clefs are given, not the old ones. The numbers that count bars or intervals are left out.
- Figs. 6, 12 and 15 show a wrong note and its correction in the same bar. Here the
  exercise is played twice: as Joseph wrote it (x), then as corrected.
- Figs. 84-88 have one cantus firmus with two separate two-part exercises (see the
  brackets in the book). Here they come one after the other.
- Fig. 13: the small 8 under the lower clef is missing in print. The interval numbers
  show that the voice sounds an octave lower, so it is written that way here.
- Fig. 181: the scan is damaged in the last two bars of the tenor. Both notes (a) were
  checked in the printed book.
- Fig. 204, bar 9: the flat printed above the staff is given in brackets, and it sounds.
- Footnotes on pp. 88 and 130: the examples that the book compares come one after the other.
- Handwritten notes in the scan are ignored.

## Changing or adding an example

The notes are in `source/fux.txt` (the format is explained at the top). After a change:

    python3 source/make.py 3        # makes Fig. 3 only

This overwrites the file of that figure, including anything changed in it with MuseScore.
Without a number, it does so for all of them.
