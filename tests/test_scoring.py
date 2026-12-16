"""得分计算的测试。"""

import unittest

from folddesigner.contact import contact_map_from_pairs, jaccard
from folddesigner.scoring import INVALID_PENALTY, Score, best_score, score


def cm(*pairs):
    return contact_map_from_pairs(list(pairs))


class ScoreTest(unittest.TestCase):
    def test_exact_match_is_perfect(self):
        target = cm((1, 5), (2, 6), (3, 9))
        result = score(target, target)
        self.assertEqual((result.hits, result.missing, result.extra), (3, 0, 0))
        self.assertTrue(result.perfect)
        self.assertEqual(result.value, 3)

    def test_missing_and_extra(self):
        target = cm((1, 5), (2, 6), (3, 9))
        current = cm((1, 5), (4, 8), (7, 11))
        result = score(current, target)
        self.assertEqual((result.hits, result.missing, result.extra), (1, 2, 2))
        self.assertFalse(result.perfect)
        self.assertEqual(result.value, -1)

    def test_extra_only_is_penalised(self):
        target = cm((1, 5))
        current = cm((1, 5), (2, 6))
        result = score(current, target)
        self.assertEqual((result.hits, result.missing, result.extra), (1, 0, 1))
        self.assertEqual(result.value, 0)
        self.assertFalse(result.perfect)

    def test_empty_current(self):
        target = cm((1, 5), (2, 6))
        result = score(frozenset(), target)
        self.assertEqual((result.hits, result.missing, result.extra), (0, 2, 0))
        self.assertEqual(result.value, 0)

    def test_empty_target(self):
        result = score(cm((1, 5)), frozenset())
        self.assertEqual((result.hits, result.missing, result.extra), (0, 0, 1))
        self.assertEqual(result.value, -1)

    def test_both_empty_is_perfect(self):
        result = score(frozenset(), frozenset())
        self.assertTrue(result.perfect)

    def test_jaccard_matches_score_components(self):
        """Jaccard 只有 contact.jaccard 一个实现，这里确认得分的三个数能还原它。

        并集大小 = |target| + |current − target| = total + extra，
        所以命中除以 (total + extra) 就是 Jaccard；报告里用得分的三个数即可。
        """
        target = cm((1, 5), (2, 6))
        current = cm((1, 5), (3, 7))
        result = score(current, target)
        self.assertAlmostEqual(jaccard(current, target),
                               result.hits / (result.total + result.extra))

    def test_describe_mentions_numbers(self):
        text = score(cm((1, 5)), cm((1, 5), (2, 6))).describe()
        self.assertIn("命中 1/2", text)
        self.assertIn("缺失 1", text)
        self.assertIn("多余 0", text)


class InvalidScoreTest(unittest.TestCase):
    def test_invalid_is_worse_than_any_valid(self):
        invalid = Score(hits=0, missing=3, extra=0, total=3, valid=False)
        worst_valid = score(cm((0, 2), (1, 3), (2, 4), (3, 5)), cm((0, 5)))
        self.assertLess(invalid.value, worst_valid.value)
        self.assertEqual(invalid.value, -INVALID_PENALTY)

    def test_invalid_is_never_perfect(self):
        invalid = Score(hits=0, missing=0, extra=0, total=0, valid=False)
        self.assertFalse(invalid.perfect)

    def test_describe_marks_failure(self):
        text = Score(hits=0, missing=0, extra=0, total=0, valid=False).describe()
        self.assertIn("折叠失败", text)


class BestScoreTest(unittest.TestCase):
    def test_picks_highest_value(self):
        target = cm((1, 5), (2, 6))
        candidates = [cm((7, 8)), cm((1, 5)), cm((1, 5), (2, 6))]
        self.assertEqual(best_score(candidates, target).value, 2)

    def test_tie_prefers_fewer_extra(self):
        target = cm((1, 5))
        candidates = [cm((1, 5), (2, 6), (3, 7)), cm((1, 5), (2, 6))]
        best = best_score(candidates, target)
        self.assertEqual(best.extra, 1)

    def test_rejects_empty(self):
        with self.assertRaises(ValueError):
            best_score([], cm((1, 5)))


if __name__ == "__main__":
    unittest.main()
