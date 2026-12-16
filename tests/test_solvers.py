"""求解器的测试。"""

import random
import unittest

from folddesigner.folding import fold
from folddesigner.levels import make_repair_level
from folddesigner.scoring import score
from folddesigner.solvers import (
    SOLVERS,
    hill_climbing,
    random_search,
    simulated_annealing,
    solve,
)

LEVEL = make_repair_level("t", 6, "intro", rng_seed=4242)


class BudgetTest(unittest.TestCase):
    def test_random_search_respects_budget(self):
        result = random_search(LEVEL, random.Random(0), budget=25)
        self.assertLessEqual(result.evaluations, 25)
        self.assertEqual(len(result.history), result.evaluations)

    def test_hill_climbing_respects_budget(self):
        result = hill_climbing(LEVEL, random.Random(0), budget=25)
        self.assertLessEqual(result.evaluations, 25)

    def test_annealing_respects_budget(self):
        result = simulated_annealing(LEVEL, random.Random(0), budget=25)
        self.assertLessEqual(result.evaluations, 25)

    def test_budget_of_one(self):
        result = hill_climbing(LEVEL, random.Random(0), budget=1)
        self.assertEqual(result.evaluations, 1)


class BehaviourTest(unittest.TestCase):
    def test_history_never_decreases(self):
        for solver in (random_search, hill_climbing, simulated_annealing):
            result = solver(LEVEL, random.Random(3), budget=40)
            for before, after in zip(result.history, result.history[1:]):
                self.assertLessEqual(before, after, f"{solver.__name__} 的最好得分下降了")

    def test_result_sequence_folds_and_matches_score(self):
        result = hill_climbing(LEVEL, random.Random(1), budget=40)
        folded = fold(result.sequence, LEVEL.seed)
        self.assertTrue(folded.ok)
        self.assertEqual(score(folded.contacts, LEVEL.target), result.score)

    def test_solved_means_perfect(self):
        result = hill_climbing(LEVEL, random.Random(1), budget=200)
        if result.solved:
            self.assertTrue(result.score.perfect)
            folded = fold(result.sequence, LEVEL.seed)
            self.assertEqual(folded.contacts, LEVEL.target)

    def test_annealing_rejects_bad_temperature(self):
        with self.assertRaises(ValueError):
            simulated_annealing(LEVEL, random.Random(0), budget=10, t_start=0.0)
        with self.assertRaises(ValueError):
            simulated_annealing(LEVEL, random.Random(0), budget=10, t_end=-1.0)

    def test_same_seed_same_result(self):
        a = simulated_annealing(LEVEL, random.Random(9), budget=30)
        b = simulated_annealing(LEVEL, random.Random(9), budget=30)
        self.assertEqual(a.sequence, b.sequence)
        self.assertEqual(a.evaluations, b.evaluations)

    def test_hill_climbing_accept_equal_moves(self):
        # 允许横向移动时，评估次数仍然受预算约束
        result = hill_climbing(LEVEL, random.Random(2), budget=20, accept_equal=True)
        self.assertLessEqual(result.evaluations, 20)


class DispatchTest(unittest.TestCase):
    def test_known_solvers(self):
        self.assertEqual(set(SOLVERS), {"random", "hill", "anneal"})

    def test_dispatch(self):
        result = solve(LEVEL, "anneal", random.Random(0), 20)
        self.assertEqual(result.solver, "模拟退火")

    def test_unknown_solver(self):
        with self.assertRaises(ValueError):
            solve(LEVEL, "genetic", random.Random(0), 20)


if __name__ == "__main__":
    unittest.main()
