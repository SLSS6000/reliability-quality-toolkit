# -*- coding: utf-8 -*-
"""quality_metrics 单元测试（标准库 unittest，无需额外依赖）。"""
import math
import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from quality_metrics import aging_drift, capability, grr  # noqa: E402


class TestCapability(unittest.TestCase):
    def test_known_values(self):
        # mean=3, s(ddof=1)=sqrt(2.5)=1.5811388, Cp=(6-0)/(6s)=0.6324555
        cap = capability([1, 2, 3, 4, 5], lsl=0, usl=6)
        self.assertEqual(cap.n, 5)
        self.assertAlmostEqual(cap.mean, 3.0, places=9)
        self.assertAlmostEqual(cap.std_within, math.sqrt(2.5), places=9)
        self.assertAlmostEqual(cap.cp, 0.6324555, places=6)
        self.assertAlmostEqual(cap.cpk, 0.6324555, places=6)
        self.assertEqual(cap.verdict, "过程能力不足（Cpk < 1.00），必须整改")

    def test_one_sided_upper(self):
        cap = capability([1, 2, 3, 4, 5], usl=6)
        self.assertTrue(math.isnan(cap.cp))
        self.assertAlmostEqual(cap.cpk, 0.6324555, places=6)

    def test_high_capability(self):
        vals = [10.0, 10.1, 9.9, 10.05, 9.95, 10.02]
        cap = capability(vals, lsl=9.0, usl=11.0)
        self.assertGreater(cap.cpk, 1.33)

    def test_zero_variation_inside_spec(self):
        cap = capability([5, 5, 5], lsl=0, usl=6)
        self.assertTrue(math.isinf(cap.cpk))
        self.assertIn("优秀", cap.verdict)

    def test_raises(self):
        with self.assertRaises(ValueError):
            capability([1.0])
        with self.assertRaises(ValueError):
            capability([1, 2, 3], lsl=None, usl=None)


class TestGRR(unittest.TestCase):
    def _perfect_df(self):
        rows = []
        for i in range(1, 11):
            for op in ("A", "B", "C"):
                for t in (1, 2, 3):
                    rows.append({"part": "P%02d" % i, "operator": op, "trial": t, "value": float(i)})
        return pd.DataFrame(rows)

    def test_perfect_measurement_system(self):
        g = grr(self._perfect_df())
        self.assertEqual(g.n_parts, 10)
        self.assertEqual(g.n_operators, 3)
        self.assertAlmostEqual(g.ev, 0.0, places=9)
        self.assertAlmostEqual(g.av, 0.0, places=9)
        self.assertAlmostEqual(g.grr, 0.0, places=9)
        self.assertAlmostEqual(g.pct_grr, 0.0, places=9)
        self.assertTrue(math.isinf(g.ndc))
        self.assertIn("可接受", g.verdict)

    def test_noisy_system_reports_percentage(self):
        df = self._perfect_df()
        df.loc[df.index[::7], "value"] += 3.0
        g = grr(df)
        self.assertGreater(g.pct_grr, 0.0)
        self.assertLessEqual(g.pct_grr, 100.0)
        self.assertGreater(g.ndc, 0)

    def test_requires_columns(self):
        with self.assertRaises(ValueError):
            grr(pd.DataFrame({"part": [1, 2], "operator": ["A", "B"], "trial": [1, 1]}))


class TestAgingDrift(unittest.TestCase):
    def test_drift_relative_to_baseline(self):
        df = pd.DataFrame({
            "sample": ["S1", "S1", "S1"],
            "hours": [0, 500, 1000],
            "freq_mhz": [26.0, 26.0 + 26.0 * 5e-6, 26.0 + 26.0 * 12e-6],
        })
        d = aging_drift(df, nominal_mhz=26.0)
        self.assertEqual(len(d), 2)
        self.assertAlmostEqual(d["drift_ppm"].tolist()[0], 5.0, places=6)
        self.assertAlmostEqual(d["drift_ppm"].tolist()[1], 12.0, places=6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
