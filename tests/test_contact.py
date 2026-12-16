"""接触图数据结构的测试。"""

import unittest

from folddesigner.contact import (
    contact_map_from_pairs,
    contact_count_by_kind,
    format_pairs,
    jaccard,
    normalize_pair,
)


class NormalizePairTest(unittest.TestCase):
    def test_orders_pair(self):
        self.assertEqual(normalize_pair(5, 3), (3, 5))
        self.assertEqual(normalize_pair(3, 5), (3, 5))

    def test_rejects_self_contact(self):
        with self.assertRaises(ValueError):
            normalize_pair(4, 4)


class ContactMapTest(unittest.TestCase):
    def test_deduplicates_and_normalizes(self):
        mapping = contact_map_from_pairs([(3, 5, "hydrophobic"), (5, 3, "hydrophobic"), (1, 2, "polar")])
        self.assertEqual(mapping, frozenset({(3, 5), (1, 2)}))

    def test_accepts_two_element_pairs(self):
        self.assertEqual(contact_map_from_pairs([[2, 4]]), frozenset({(2, 4)}))

    def test_empty(self):
        self.assertEqual(contact_map_from_pairs([]), frozenset())

    def test_format_is_sorted_and_stable(self):
        mapping = contact_map_from_pairs([(3, 9), (1, 5), (2, 6)])
        self.assertEqual(format_pairs(mapping), "(1,5) (2,6) (3,9)")

    def test_format_empty(self):
        self.assertEqual(format_pairs(frozenset()), "（无接触）")


class JaccardTest(unittest.TestCase):
    def test_identical(self):
        a = frozenset({(1, 2), (3, 4)})
        self.assertEqual(jaccard(a, a), 1.0)

    def test_partial(self):
        a = frozenset({(1, 2), (3, 4)})
        b = frozenset({(1, 2), (5, 6)})
        self.assertAlmostEqual(jaccard(a, b), 1 / 3)

    def test_disjoint(self):
        self.assertEqual(jaccard(frozenset({(1, 2)}), frozenset({(3, 4)})), 0.0)

    def test_both_empty_is_one(self):
        self.assertEqual(jaccard(frozenset(), frozenset()), 1.0)


class KindCountTest(unittest.TestCase):
    def test_counts_by_kind(self):
        counts = contact_count_by_kind([(1, 3, "hydrophobic"), (2, 4, "polar"), (5, 7, "hydrophobic")])
        self.assertEqual(counts, {"hydrophobic": 2, "polar": 1})


if __name__ == "__main__":
    unittest.main()
