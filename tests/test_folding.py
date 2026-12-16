"""折叠评估器的测试：确定性重放、接触提取的独立实现对照、异常输入。"""

import math
import unittest

from folddesigner.contact import contact_map_from_pairs
from folddesigner.folding import (
    DEFAULT_SEED,
    cache_info,
    candidate_pairs,
    clear_cache,
    fold,
    fold_ensemble,
)
from folddesigner.physics.physics13 import DEFAULTS, RESIDUES, Fold

SEQUENCES = ["HPKRQIJABCDEF", "HHHPPPHHHPHP", "ABCDEFHIJKPQR", "PPRRQQIJJHKK"]


def brute_force_contacts(sequence, positions, options):
    """不借助网格，直接两两枚举，算出吸引接触对。

    物理模块的 ``Fold.contact_pairs()`` 用网格加速，只看相邻格子里的残基。
    这里按定义逐对计算，是一份独立实现，用来确认网格加速没有漏掉或重复接触。
    """
    pairs = []
    for i in range(len(sequence)):
        for j in range(i + 2, len(sequence)):
            definition_i = RESIDUES[sequence[i]]
            definition_j = RESIDUES[sequence[j]]
            charge_i, charge_j = definition_i["charge"], definition_j["charge"]
            if charge_i and charge_j:
                if charge_i == charge_j:
                    continue
                kind = "charge"
            elif (definition_i["category"] == definition_j["category"]
                  and sequence[i] != "F" and sequence[j] != "F"):
                kind = definition_i["category"]
            else:
                continue
            distance = math.hypot(positions[j][0] - positions[i][0],
                                  positions[j][1] - positions[i][1])
            if options["interaction_min"] < distance < options["interaction_max"]:
                pairs.append((i, j, kind))
    return pairs


class DeterminismTest(unittest.TestCase):
    def test_same_seed_same_result_without_cache(self):
        for sequence in SEQUENCES:
            clear_cache()
            first = fold(sequence, DEFAULT_SEED)
            clear_cache()
            second = fold(sequence, DEFAULT_SEED)
            self.assertEqual(first, second, f"{sequence} 两次折叠结果不一致")

    def test_different_seed_differs_or_equal_but_stable(self):
        # 不同种子允许得到相同接触图，但结果必须各自稳定
        for seed in (DEFAULT_SEED, DEFAULT_SEED + 1):
            clear_cache()
            first = fold("HPKRQIJABCDEF", seed)
            clear_cache()
            second = fold("HPKRQIJABCDEF", seed)
            self.assertEqual(first, second)

    def test_cached_result_matches_fresh_result(self):
        clear_cache()
        fresh = fold("HHHPPPHHHPHP", DEFAULT_SEED)
        cached = fold("HHHPPPHHHPHP", DEFAULT_SEED)
        self.assertEqual(fresh, cached)

    def test_cache_info_counts_hits_and_misses(self):
        clear_cache()
        self.assertEqual(cache_info(), {"hits": 0, "misses": 0, "size": 0})
        fold("HHHPPPHHHPHP", DEFAULT_SEED)
        self.assertEqual(cache_info()["misses"], 1)
        fold("HHHPPPHHHPHP", DEFAULT_SEED)
        self.assertEqual(cache_info()["hits"], 1)
        clear_cache()
        self.assertEqual(cache_info(), {"hits": 0, "misses": 0, "size": 0})

    def test_ensemble_uses_incrementing_seeds(self):
        results = fold_ensemble("HPKRQIJABCDEF", DEFAULT_SEED, restarts=3)
        self.assertEqual(len(results), 3)
        self.assertEqual([r.seed for r in results],
                         [DEFAULT_SEED * 1000, DEFAULT_SEED * 1000 + 1, DEFAULT_SEED * 1000 + 2])

    def test_ensemble_rejects_zero(self):
        with self.assertRaises(ValueError):
            fold_ensemble("HPKRQIJABCDEF", DEFAULT_SEED, restarts=0)


class ContactExtractionTest(unittest.TestCase):
    def test_matches_independent_implementation(self):
        for sequence in SEQUENCES:
            result = fold(sequence, DEFAULT_SEED)
            self.assertTrue(result.ok, f"{sequence} 折叠失败：{result.error}")
            reference = Fold(sequence, [list(p) for p in result.positions])
            self.assertEqual(sorted(reference.contact_pairs()),
                             sorted(brute_force_contacts(sequence, result.positions, DEFAULTS)),
                             f"{sequence} 网格实现与逐对实现不一致")

    def test_result_contacts_match_kinds(self):
        for sequence in SEQUENCES:
            result = fold(sequence, DEFAULT_SEED)
            self.assertEqual(result.contacts, contact_map_from_pairs(result.contact_kinds))

    def test_contacts_are_candidate_pairs(self):
        for sequence in SEQUENCES:
            result = fold(sequence, DEFAULT_SEED)
            self.assertTrue(result.contacts <= candidate_pairs(sequence),
                            f"{sequence} 出现了不可能形成的接触")

    def test_no_self_or_adjacent_contacts(self):
        for sequence in SEQUENCES:
            for i, j in fold(sequence, DEFAULT_SEED).contacts:
                self.assertLess(i, j)
                self.assertGreaterEqual(j - i, 2)


class FoldWithConfigTest(unittest.TestCase):
    """``fold_with_config`` 和 ``fold`` 必须走同一套折叠逻辑。

    这两个函数以前是两份几乎相同的代码，改了一处忘了另一处就会不一致。
    """

    def test_baseline_config_matches_plain_fold(self):
        from folddesigner.folding import fold_with_config
        from folddesigner.initial import baseline_config

        for sequence in SEQUENCES:
            expected = fold(sequence, DEFAULT_SEED)
            got = fold_with_config(sequence, DEFAULT_SEED, baseline_config(len(sequence)))
            self.assertEqual(got, expected, f"{sequence} 两条路径结果不一致")

    def test_custom_config_is_honoured(self):
        from folddesigner.folding import fold_with_config
        from folddesigner.physics.continuous_anneal import ContinuousAnnealingConfig

        result = fold_with_config("HPKRQIJABCDEF", DEFAULT_SEED,
                                  ContinuousAnnealingConfig(steps=1))
        self.assertTrue(result.ok)


class InputValidationTest(unittest.TestCase):
    def test_rejects_single_residue(self):
        with self.assertRaises(ValueError):
            fold("H")

    def test_rejects_unknown_letter(self):
        with self.assertRaises(ValueError):
            fold("HPZ")

    def test_normalizes_case_and_spaces(self):
        self.assertEqual(fold(" h p k r ").sequence, "HPKR")

    def test_shortest_sequence(self):
        result = fold("HP")
        self.assertTrue(result.ok)
        self.assertEqual(result.contacts, frozenset())


if __name__ == "__main__":
    unittest.main()
