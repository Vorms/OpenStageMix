"""Generate the CC0 Old 100th demonstration PDF and two raster pages.

Optional offline tools only: ReportLab, Poppler (pdftoppm), Noto Music font.
Uses the exact public-domain note sequence already in generate_hymn.py.
No audio is generated; no application or server dependency is added.
"""
import argparse
from pathlib import Path
import subprocess

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from generate_hymn import NOTES

WIDTH, HEIGHT = 720, 420
SCORE_DIR = Path(__file__).resolve().parents[1] / "examples" / "score"
# Index in diatonic steps above the bottom line E4 of a treble staff.
STAFF_STEP = {62: -1, 64: 0, 66: 1, 67: 2, 69: 3, 71: 4, 72: 5, 74: 6}


def phrase(pdf, notes, number, y):
    """Draw an unbarred phrase, retaining the fixture's half and whole notes."""
    pdf.setFont("Helvetica", 11)
    pdf.drawString(48, y + 69, f"Phrase {number}")
    pdf.setLineWidth(0.65)
    for line in range(5):
        pdf.line(48, y + line * 12, 672, y + line * 12)
    pdf.setFont("Music", 40)
    pdf.drawString(53, y + 4, "\U0001d11e")
    pdf.setFont("Helvetica", 20)
    pdf.drawString(92, y + 41, "#")  # F-sharp key signature on the top line
    for index, (midi, beats) in enumerate(notes):
        x = 138 + index * 70
        step = STAFF_STEP[midi]
        ny = y + step * 6
        pdf.setLineWidth(1.8)
        # Both note values are hollow. A half note has a stem; a whole does not.
        half = beats == 2
        rx = 7 if half else 9
        pdf.ellipse(x-rx, ny-4.5, x+rx, ny+4.5, stroke=1, fill=0)
        if half:
            pdf.setLineWidth(1.2)
            if step >= 4:
                pdf.line(x-rx, ny, x-rx, ny-35)
            else:
                pdf.line(x+rx, ny, x+rx, ny+35)
    pdf.setLineWidth(1.1)
    pdf.line(672, y, 672, y+48)


def generate(output, font):
    output.mkdir(parents=True, exist_ok=True)
    pdfmetrics.registerFont(TTFont("Music", str(font)))
    target = output / "old-100th.pdf"
    pdf = canvas.Canvas(str(target), pagesize=(WIDTH, HEIGHT), invariant=1)
    pdf.setTitle("Old 100th - demonstration score")
    pdf.setAuthor("OpenStageMix Practice")
    for page in range(2):
        pdf.setFont("Helvetica-Bold", 27)
        pdf.drawString(48, 370, "Old 100th")
        pdf.setFont("Helvetica", 12)
        pdf.drawString(48, 346, "Genevan Psalter (1551) | Melody | G major")
        for row, y in enumerate((230, 100)):
            index = page * 2 + row
            phrase(pdf, NOTES[index*8:(index+1)*8], index+1, y)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(48, 30, "Public-domain melody. CC0 test engraving. Half and whole notes follow the existing fixture.")
        pdf.drawRightString(672, 30, f"{page+1} / 2")
        pdf.showPage()
    pdf.save()
    subprocess.run(["pdftoppm", "-r", "144", "-png", str(target),
                    str(output / "page")], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", required=True, type=Path, help="NotoMusic-Regular.ttf")
    parser.add_argument("--output", default=SCORE_DIR, type=Path)
    args = parser.parse_args()
    generate(args.output, args.font)
