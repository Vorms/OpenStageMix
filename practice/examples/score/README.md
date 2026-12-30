# Demonstration score: Old 100th

Genevan Psalter (1551), attributed to Louis Bourgeois. The source is the
public-domain edition already identified in [the example README](../README.md)
and transcribed in [Mutopia 194](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=194).
This newly engraved test score uses exactly the project fixture note values
in `tools/generate_hymn.py`; it is not a reproduction of a modern edition.
The two-page engraving and PNG previews are dedicated to the public domain
under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
Noto Music is embedded as a font subset (SIL Open Font License).

The PDF may be displayed independently of playback. Only the explicit matching
Old 100th demonstration is time-associated in v0.0.20; do not use it as
the score for a private/imported song.

The PNGs are rasterized from the actual PDF at 144 DPI (1440 x 840 pixels).
They avoid native PDF plugin requirements on older Android browsers.
To regenerate, install ReportLab and Poppler on a development machine and run
`python tools/generate_demo_score.py --font /path/to/NotoMusic-Regular.ttf`
from practice. These are optional build-time tools, not player dependencies.

From v0.0.20, `tools/prepare_score_demo.py` produces matching isolated
local audio fixtures and `tools/generate_score_map.py` reproduces the
read-only timing/geometry map. Only explicit demo mode follows that map.
The same PDF remains unassociated when displaying it alongside other songs.

For v0.0.23 the browser generates responsive notation from the existing
CC0 demonstration fixture. Regenerate its notation data offline with
`python tools/generate_score_notation.py` (Pillow required); the original
PDF and two page images are preserved. No private audio is included.
