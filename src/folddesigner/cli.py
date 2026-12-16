"""命令行游戏。

三个子命令：

- ``list``：列出关卡
- ``play``：玩一关（交互式）
- ``solve``：让自动求解器演示一关

示例（在项目根目录）::

    python -m folddesigner.cli list
    python -m folddesigner.cli play --level intro-8-1
    python -m folddesigner.cli solve --level standard-10-1 --solver anneal --budget 200
"""

from __future__ import annotations

import argparse
import os
import random
import sys
from typing import List, Optional

from .contact import format_pairs
from .console import force_utf8_output
from .folding import DEFAULT_SEED, fold
from .levels import Level, apply_move, load_levels, make_repair_level
from .render import (
    render_contact_matrix,
    render_conformation,
    render_index_row,
    render_sequence,
)
from .scoring import score
from .solvers import SOLVERS, solve

DATA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "levels.json")

# --random 的链长范围。
# 下限 4：长度 3 最多只有 (0,2) 一对可能接触，而关卡要求目标至少
# max(2, 链长/4) = 2 对，所以 3 以下永远生成不出有解的关卡。
# 上限 20：再长则一次折叠接近一秒，而交互模式每改一个字母都要折叠一次。
MIN_RANDOM_LENGTH = 4
MAX_RANDOM_LENGTH = 20


def _load() -> List[Level]:
    if not os.path.isfile(DATA):
        raise SystemExit(f"找不到关卡文件 {DATA}，请先运行 python scripts/make_levels.py")
    return load_levels(DATA)


def _find(levels: List[Level], level_id: str) -> Level:
    for level in levels:
        if level.level_id == level_id:
            return level
    raise SystemExit(f"没有这一关：{level_id}。用 list 子命令看看有哪些关卡。")


def _draw(level: Level, sequence: str, steps_left: int, show_broken: bool) -> None:
    result = fold(sequence, level.seed)
    print()
    print("=" * 60)
    print(level.describe())
    print("-" * 60)
    print("目标接触: " + format_pairs(level.target))
    print("下标    : " + render_index_row(level.length))
    print("当前序列: " + render_sequence(sequence,
                                          broken=level.broken if show_broken else ()))
    print()
    if not result.ok:
        print("这条序列在当前种子下没有合法构象，换个字母试试。")
        print(f"剩余步数: {steps_left}")
        return
    current = score(result.contacts, level.target)
    print("当前接触: " + format_pairs(result.contacts))
    print("得分    : " + current.describe())
    print()
    print(render_contact_matrix(result.contacts, level.target, level.length))
    print()
    print(render_conformation(sequence, result.positions, result.contacts))
    print()
    print(f"剩余步数: {steps_left}")
    if current.perfect:
        print("** 通关！当前序列折叠出的接触图和目标完全一致。 **")


def cmd_list(args: argparse.Namespace) -> int:
    levels = _load()
    for level in levels:
        print(f"{level.level_id:<18} 长度 {level.length:>2}  目标 {len(level.target)} 对  "
              f"被破坏 {len(level.broken)} 处  步数上限 {level.max_steps}")
    print(f"\n共 {len(levels)} 关")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    level = _find(_load(), args.level)
    _draw(level, level.start, level.max_steps, level.reveal)
    return 0


def _blank_sequence(level: Level) -> str:
    """从零设计模式的起点：整条序列都用同一种"惰性"字母。

    优先用极性的 P（不容易形成接触），字母表里没有 P 就用第一个字母。
    """
    letter = "P" if "P" in level.alphabet else level.alphabet[0]
    return letter * level.length


def cmd_play(args: argparse.Namespace) -> int:
    if args.random:
        if args.length < MIN_RANDOM_LENGTH:
            raise SystemExit(
                f"--length 至少为 {MIN_RANDOM_LENGTH}。更短的链形不成足够的接触，"
                f"生成不出有解的关卡。")
        if args.length > MAX_RANDOM_LENGTH:
            raise SystemExit(
                f"--length 最多为 {MAX_RANDOM_LENGTH}。更长的链折叠一次要几秒，"
                f"交互体验会很差。")
        try:
            level = make_repair_level("random", args.length, args.difficulty,
                                      rng_seed=random.randrange(1 << 30), fold_seed=DEFAULT_SEED)
        except (RuntimeError, ValueError) as exc:
            # 随机生成本来就可能失败（折叠不出足够接触、突变没破坏结构等），
            # 这不是程序出错，不该给用户一屏堆栈。
            raise SystemExit(f"没能生成随机关卡：{exc}\n再试一次，或换一个 --length / --difficulty。")
    else:
        level = _find(_load(), args.level)

    if args.blank:
        sequence = _blank_sequence(level)
        steps_left = level.length * 3
        reveal = False
        print("从零设计模式：整条序列都是空白字母，步数上限放宽。")
    else:
        sequence = level.start
        steps_left = level.max_steps
        reveal = level.reveal
    initial_steps = steps_left

    print("输入 set <位置> <字母> 改一个位置；show 重画；hint 标出被破坏的位置；")
    print("reset 回到起点；quit 退出。位置从 0 开始数。")
    _draw(level, sequence, steps_left, reveal)

    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        parts = line.split()
        command = parts[0].lower()

        if command in ("quit", "exit", "q"):
            print(f"原始序列是 {level.solution}，被破坏的位置是 {list(level.broken)}")
            return 0
        if command == "show":
            _draw(level, sequence, steps_left, reveal)
            continue
        if command == "reset":
            sequence = _blank_sequence(level) if args.blank else level.start
            steps_left = level.length * 3 if args.blank else level.max_steps
            print("已回到起点。")
            _draw(level, sequence, steps_left, reveal)
            continue
        if command == "hint":
            if args.blank:
                print("从零设计模式没有可提示的位置。")
                continue
            reveal = True
            print(f"被破坏的位置是 {list(level.broken)}。")
            _draw(level, sequence, steps_left, reveal)
            continue
        if command == "set":
            if len(parts) != 3:
                print("用法：set <位置> <字母>")
                continue
            try:
                position = int(parts[1])
                letter = parts[2].upper()
                if len(letter) != 1:
                    raise ValueError
            except ValueError:
                print("位置必须是整数，字母必须是单个字符。")
                continue
            if letter not in level.alphabet:
                print(f"这一关只能用这些字母：{level.alphabet}")
                continue
            if not 0 <= position < level.length:
                print(f"位置要在 0 到 {level.length - 1} 之间。")
                continue
            if letter == sequence[position]:
                print("这个位置已经是这个字母了。")
                continue
            if steps_left <= 0:
                print("步数用完了。输入 reset 重新开始。")
                continue
            sequence = apply_move(sequence, position, letter)
            steps_left -= 1
            _draw(level, sequence, steps_left, reveal)
            result = fold(sequence, level.seed)
            if result.ok and score(result.contacts, level.target).perfect:
                print(f"用了 {initial_steps - steps_left} 步通关。")
                return 0
            continue

        print("不认识这个命令。可用：set / show / hint / reset / quit")

    return 0


def cmd_solve(args: argparse.Namespace) -> int:
    if args.budget < 1:
        # 求解器至少要评估一次起始序列，预算 0 或负数没有意义。
        raise SystemExit("--budget 至少为 1。")
    level = _find(_load(), args.level)
    rng = random.Random(args.seed)
    result = solve(level, args.solver, rng, args.budget)
    print(level.describe())
    print(result.describe())
    print("找到的序列: " + result.sequence)
    print("原始序列  : " + level.solution)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="folddesigner", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="列出所有关卡").set_defaults(func=cmd_list)

    show = sub.add_parser("show", help="查看一关的初始状态")
    show.add_argument("--level", required=True)
    show.set_defaults(func=cmd_show)

    play = sub.add_parser("play", help="玩一关")
    play.add_argument("--level", default=None, help="关卡编号，例如 intro-8-1")
    play.add_argument("--random", action="store_true", help="现场随机生成一关")
    play.add_argument("--difficulty", default="intro", choices=["intro", "standard", "challenge"])
    play.add_argument("--length", type=int, default=8)
    play.add_argument("--blank", action="store_true",
                      help="从零设计模式：不用被破坏的序列，改从空白序列开始")
    play.set_defaults(func=cmd_play)

    solver = sub.add_parser("solve", help="让自动求解器演示一关")
    solver.add_argument("--level", required=True)
    solver.add_argument("--solver", default="anneal", choices=sorted(SOLVERS))
    solver.add_argument("--budget", type=int, default=200, help="最多评估多少次")
    solver.add_argument("--seed", type=int, default=0, help="求解器随机种子")
    solver.set_defaults(func=cmd_solve)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    # 输出含中文，重定向到非 UTF-8 的流时会崩，先统一成 UTF-8。
    force_utf8_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "play":
        if not args.random and not args.level:
            parser.error("play 需要 --level 或 --random")
        if args.random and args.level:
            # 以前这里会静默忽略 --level，让人以为玩的是指定的那一关。
            parser.error("--level 和 --random 不能同时给：前者玩指定关卡，后者现场随机生成")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
