"""关卡生成与修复模式的测试。"""

import tempfile
import os
import unittest

from folddesigner.folding import DEFAULT_SEED, candidate_pairs, fold
from folddesigner.levels import (
    DIFFICULTIES,
    INTRO_ALPHABET,
    Level,
    apply_move,
    dump_levels,
    load_levels,
    make_repair_level,
    random_sequence,
)
from folddesigner.physics.physics13 import LETTERS
from folddesigner.scoring import score

import random


class ApplyMoveTest(unittest.TestCase):
    def test_replaces_one_position(self):
        self.assertEqual(apply_move("HPKR", 1, "Q"), "HQKR")

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            apply_move("HPKR", 4, "Q")
        with self.assertRaises(ValueError):
            apply_move("HPKR", -1, "Q")

    def test_rejects_unknown_letter(self):
        with self.assertRaises(ValueError):
            apply_move("HPKR", 0, "Z")

    def test_accepts_lowercase(self):
        self.assertEqual(apply_move("HPKR", 0, "q"), "QPKR")


class RandomSequenceTest(unittest.TestCase):
    def test_uses_only_alphabet(self):
        rng = random.Random(5)
        sequence = random_sequence(20, INTRO_ALPHABET, rng)
        self.assertEqual(len(sequence), 20)
        self.assertTrue(set(sequence) <= set(INTRO_ALPHABET))

    def test_rejects_short(self):
        with self.assertRaises(ValueError):
            random_sequence(1, LETTERS, random.Random(0))


class MakeRepairLevelTest(unittest.TestCase):
    def _check(self, level):
        # 原始序列一定能通关
        solved = fold(level.solution, level.seed)
        self.assertTrue(solved.ok)
        self.assertEqual(solved.contacts, level.target)
        self.assertTrue(score(solved.contacts, level.target).perfect)

        # 起始序列确实被破坏了
        started = fold(level.start, level.seed)
        self.assertTrue(started.ok)
        self.assertNotEqual(started.contacts, level.target)

        # 被改的位置上字母确实不同，其余位置相同
        self.assertEqual(len(level.solution), len(level.start))
        differing = [i for i, (a, b) in enumerate(zip(level.solution, level.start)) if a != b]
        self.assertEqual(sorted(differing), sorted(level.broken))

        # 目标在物理上可实现
        self.assertTrue(level.target <= candidate_pairs(level.solution))
        self.assertTrue(level.target)
        self.assertGreaterEqual(level.max_steps, len(level.broken))

    def test_intro_level(self):
        level = make_repair_level("t1", 8, "intro", rng_seed=1)
        self._check(level)
        self.assertTrue(level.reveal)
        self.assertTrue(set(level.solution) <= set(INTRO_ALPHABET))
        self.assertTrue(set(level.start) <= set(INTRO_ALPHABET))

    def test_standard_level(self):
        level = make_repair_level("t2", 12, "standard", rng_seed=2)
        self._check(level)
        self.assertTrue(level.reveal)
        self.assertEqual(level.alphabet, LETTERS)

    def test_challenge_level(self):
        level = make_repair_level("t3", 12, "challenge", rng_seed=3)
        self._check(level)
        self.assertFalse(level.reveal)

    def test_same_rng_seed_same_level(self):
        a = make_repair_level("t4", 10, "standard", rng_seed=99)
        b = make_repair_level("t4", 10, "standard", rng_seed=99)
        self.assertEqual(a, b)

    def test_rejects_unknown_difficulty(self):
        with self.assertRaises(ValueError):
            make_repair_level("t5", 8, "easy", rng_seed=1)


class MinimumTargetTest(unittest.TestCase):
    def test_scales_with_length(self):
        from folddesigner.levels import minimum_target_size

        self.assertEqual(minimum_target_size(6), 2)
        self.assertEqual(minimum_target_size(8), 2)
        self.assertEqual(minimum_target_size(10), 2)
        self.assertEqual(minimum_target_size(12), 3)

    def test_generated_levels_respect_minimum(self):
        from folddesigner.levels import minimum_target_size

        for length in (6, 8, 10, 12):
            level = make_repair_level("t", length, "standard", rng_seed=length)
            self.assertGreaterEqual(len(level.target), minimum_target_size(length))


class SerializationTest(unittest.TestCase):
    def test_round_trip(self):
        level = make_repair_level("t6", 10, "standard", rng_seed=7)
        restored = Level.from_dict(level.to_dict())
        self.assertEqual(level, restored)

    def test_dump_and_load(self):
        levels = [make_repair_level(f"t{i}", 10, "standard", rng_seed=i) for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "levels.json")
            dump_levels(levels, path, note="test")
            loaded = load_levels(path)
        self.assertEqual(levels, loaded)


if __name__ == "__main__":
    unittest.main()
