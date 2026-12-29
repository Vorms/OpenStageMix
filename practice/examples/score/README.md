# Demonstration score: Old 100th

Genevan Psalter (1551), attributed to Louis Bourgeois. The source is the
public-domain edition already identified in [the example README](../README.md)
and transcribed in [Mutopia 194](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=194).
This newly engraved test score uses exactly the project fixture note values
in `tools/generate_hymn.py`; it is not a reproduction of a modern edition.
The two-page engraving and PNG previews are dedicated to the public domain
under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
Noto Music is embedded as a font subset (SIL Open Font License).

The PDF is for testing display and page navigation only. It is deliberately
**not associated with the selected playback recording**, and it has no timing
map. Do not use it as the score for a private/imported song.

The PNGs are rasterized from the actual PDF at 144 DPI (1440 x 840 pixels).
They avoid native PDF plugin requirements on older Android browsers.
To regenerate, install ReportLab and Poppler on a development machine and run
`python tools/generate_demo_score.py --font /path/to/NotoMusic-Regular.ttf`
from practice. These are optional build-time tools, not player dependencies.
