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
