"""命令行入口的测试（不涉及交互输入）。"""

import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout

from folddesigner import cli
from folddesigner.levels import make_repair_level


class ParserTest(unittest.TestCase):
    def test_subcommands_exist(self):
        parser = cli.build_parser()
        for argv in (["list"], ["show", "--level", "intro-6-1"],
                     ["play", "--level", "intro-6-1"], ["solve", "--level", "intro-6-1"]):
            args = parser.parse_args(argv)
            self.assertTrue(callable(args.func))

    def test_play_requires_level_or_random(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["play"])

    def test_solve_rejects_unknown_solver(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["solve", "--level", "intro-6-1", "--solver", "genetic"])

    def test_solve_defaults(self):
        args = cli.build_parser().parse_args(["solve", "--level", "intro-6-1"])
        self.assertEqual(args.solver, "anneal")
        self.assertEqual(args.budget, 200)


class ListTest(unittest.TestCase):
    def test_list_runs(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(["list"])
        self.assertEqual(code, 0)
        self.assertIn("intro-6-1", buffer.getvalue())

    def test_unknown_level_exits(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["show", "--level", "no-such-level"])


class BlankSequenceTest(unittest.TestCase):
    def test_prefers_polar_p(self):
        level = make_repair_level("t", 6, "standard", rng_seed=11)
        self.assertEqual(cli._blank_sequence(level), "P" * level.length)

    def test_falls_back_when_p_missing(self):
        # 入门关的字母表里其实有 P，所以手工构造一个没有 P 的关卡来测回退分支
        from folddesigner.contact import contact_map_from_pairs
        from folddesigner.levels import Level

        level = Level(level_id="x", difficulty="custom", length=4, alphabet="HKR",
                      seed=1, target=contact_map_from_pairs([(0, 2)]), solution="HKHK",
                      start="HKKH", broken=(1,), reveal=False, max_steps=3)
        self.assertEqual(cli._blank_sequence(level), "H" * 4)

    def test_blank_sequence_folds(self):
        from folddesigner.folding import fold

        level = make_repair_level("t", 8, "standard", rng_seed=13)
        self.assertTrue(fold(cli._blank_sequence(level), level.seed).ok)


class DataFileTest(unittest.TestCase):
    def test_data_file_exists(self):
        self.assertTrue(os.path.isfile(cli.DATA),
                        "缺少 data/levels.json，请先运行 python scripts/make_levels.py")

    def test_all_levels_load(self):
        levels = cli._load()
        self.assertEqual(len(levels), 30)


if __name__ == "__main__":
    unittest.main()
