"""Map is regenerated from the same notes and coordinates as the public-domain fixture."""
import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from generate_score_map import render, timing_map


class ScoreMapTests(unittest.TestCase):
    def test_generated_map_matches_source(self):
        self.assertEqual((ROOT/"src"/"score-map.js").read_text(),render())
        data=timing_map()
        self.assertEqual(data["sourceFrames"],48*48000)
        self.assertEqual(data["cues"][16]["start"],24*48000)

    def test_responsive_notation_matches_source(self):
        import json
        import re
        from generate_hymn import NOTES, BEAT
        from generate_score_notation import STEPS
        data = (ROOT / "src" / "score-notation.js").read_text()
        notes = json.loads(re.search(r"export const NOTES = (.*);", data)[1])
        self.assertEqual(notes, [[STEPS[pitch], beats == 2] for pitch, beats in NOTES])
        tempo = float(re.search(r"export const TEMPO_BPM = ([0-9.]+);", data)[1])
        self.assertEqual(tempo, 60 / BEAT)
