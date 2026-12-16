"""初始构象与长度缩放配置的测试。"""

import math
import random
import unittest

from folddesigner.initial import baseline_config, config_for_length, random_saw_initial
from folddesigner.physics.continuous_anneal import ContinuousAnnealingConfig


class RandomSawInitialTest(unittest.TestCase):
    def test_length_and_unit_bonds(self):
        rng = random.Random(42)
        positions = random_saw_initial(12, rng)
        self.assertEqual(len(positions), 12)
        for a, b in zip(positions, positions[1:]):
            distance = math.hypot(b[0] - a[0], b[1] - a[1])
            # 刚性旋转保持键长，格点路径的键长恰好是 1
            self.assertAlmostEqual(distance, 1.0, places=9)

    def test_no_overlap(self):
        rng = random.Random(7)
        positions = random_saw_initial(20, rng)
        rounded = {(round(x, 6), round(y, 6)) for x, y in positions}
        self.assertEqual(len(rounded), len(positions))

    def test_same_seed_same_result(self):
        a = random_saw_initial(14, random.Random(2026))
        b = random_saw_initial(14, random.Random(2026))
        self.assertEqual(a, b)

    def test_different_seed_differs(self):
        a = random_saw_initial(14, random.Random(1))
        b = random_saw_initial(14, random.Random(2))
        self.assertNotEqual(a, b)

    def test_shortest_length(self):
        positions = random_saw_initial(2, random.Random(3))
        self.assertEqual(len(positions), 2)


class ConfigForLengthTest(unittest.TestCase):
    def test_scales_with_length(self):
        base = ContinuousAnnealingConfig()
        short = config_for_length(base, 8)
        long = config_for_length(base, 16)
        self.assertEqual(short.relax_iterations, base.relax_iterations)
        self.assertEqual(long.relax_iterations, base.relax_iterations * 2)

    def test_capped(self):
        base = ContinuousAnnealingConfig()
        very_long = config_for_length(base, 200)
        self.assertEqual(very_long.relax_iterations, base.relax_iterations * 2)

    def test_never_below_one(self):
        base = ContinuousAnnealingConfig()
        short = config_for_length(base, 2)
        self.assertEqual(short.relax_iterations, base.relax_iterations)

    def test_rejects_too_short(self):
        with self.assertRaises(ValueError):
            config_for_length(ContinuousAnnealingConfig(), 1)

    def test_rejects_bad_cap(self):
        with self.assertRaises(ValueError):
            config_for_length(ContinuousAnnealingConfig(), 8, relaxation_cap=0.5)

    def test_baseline_matches_default(self):
        self.assertEqual(baseline_config(8), ContinuousAnnealingConfig())


if __name__ == "__main__":
    unittest.main()
