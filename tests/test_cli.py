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


class ArgumentValidationTest(unittest.TestCase):
    """参数校验：非法参数应该给一句话提示，而不是一屏堆栈。"""

    def test_play_rejects_level_together_with_random(self):
        # 以前 --random 会静默忽略 --level，让人以为玩的是指定那一关
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["play", "--level", "intro-6-1", "--random"])

    def test_play_rejects_too_short_random_length(self):
        # 长度 3 最多只有 (0,2) 一对可能接触，达不到目标下限，
        # 以前会在 200 次尝试后抛 RuntimeError 堆栈
        for length in (-3, 0, 1, 2, 3):
            with self.subTest(length=length):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                    cli.main(["play", "--random", "--length", str(length)])
                self.assertIn("--length", str(caught.exception))

    def test_play_rejects_too_long_random_length(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            cli.main(["play", "--random", "--length", "200"])
        self.assertIn("--length", str(caught.exception))

    def test_solve_rejects_nonpositive_budget(self):
        # 预算 0 以前照样评估一次，和"预算就是评估次数"的说法矛盾
        for budget in ("0", "-5"):
            with self.subTest(budget=budget):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                    cli.main(["solve", "--level", "intro-6-1", "--budget", budget])
                self.assertIn("--budget", str(caught.exception))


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


class OutputEncodingTest(unittest.TestCase):
    """输出被重定向到非 UTF-8 的流时不能崩。"""

    def test_list_survives_non_utf8_redirect(self):
        # 英文版 Windows 上把输出重定向到文件时用的是 cp1252，中文会抛
        # UnicodeEncodeError；现在统一成 UTF-8，既不崩，写出来的也是 UTF-8。
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="cp1252")
        with redirect_stdout(stream):
            code = cli.main(["list"])
        stream.flush()
        self.assertEqual(code, 0)
        self.assertIn("共 30 关", raw.getvalue().decode("utf-8"))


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
