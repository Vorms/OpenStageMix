"""Optional diagnostic tests; run explicitly with NumPy and SciPy installed."""
import unittest
import numpy as np
from tools.analyze_block_capture import align_and_compare, RATE

class CaptureAnalysisTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(2*RATE)/RATE
        self.ref=.03*np.sin(2*np.pi*330*t)*(0.65+0.35*np.cos(2*np.pi*t/7))
        self.recorded=np.r_[np.zeros(RATE),self.ref*.6,np.zeros(RATE)]
    def test_alignment_with_gain_and_preroll(self):
        result=align_and_compare(self.ref,self.recorded)
        self.assertEqual(result["alignment_offset_s"],1)
        self.assertGreater(result["correlation_abs"],.99999)
        self.assertAlmostEqual(result["fitted_gain"],.6,places=9)
        self.assertLess(result["residual_rms"],1e-9)
    def test_injected_jump_is_located(self):
        self.recorded[RATE+RATE+100]+=.1
        result=align_and_compare(self.ref,self.recorded)
        self.assertAlmostEqual(result["top_residual_jumps"][0]["time_s"],1+100/RATE,places=3)
    def test_short_capture_rejected(self):
        with self.assertRaises(ValueError):
            align_and_compare(self.ref,self.recorded[:10])
