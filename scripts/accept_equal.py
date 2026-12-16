"""贪心爬山 ``accept_equal`` 的对照实验。

``hill_climbing`` 有一个 ``accept_equal`` 参数：开启后也接受得分相同的邻居，
可以在"平台"上横向移动。它一直存在于代码里，但四组实验一次都没用过，
README 讨论爬山为什么赢、退火为什么输时也没提过它。

这个对照沿用温度扫描的那批关卡，每关 3 个种子、预算 100 次评估，
只改这一个变量，看它对通关率和通关时平均评估次数的影响。

用法（在项目根目录）::

    python scripts/accept_equal.py
    python scripts/accept_equal.py --seeds 5 --levels 18

结果写到 ``docs/accept_equal.json``。
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from analysis import pick_levels  # noqa: E402
from folddesigner.console import force_utf8_output  # noqa: E402
from folddesigner.levels import load_levels  # noqa: E402
from folddesigner.solvers import hill_climbing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = os.path.join(ROOT, "data", "levels.json")
OUTPUT = os.path.join(ROOT, "docs", "accept_equal.json")

# (标签, 说明, 是否接受得分相同的邻居)
VARIANTS = [
    ("hill", "爬山 accept_equal=False（现默认）", False),
    ("hill_equal", "爬山 accept_equal=True", True),
]


def main() -> int:
    force_utf8_output()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--levels", type=int, default=12)
    args = parser.parse_args()

    levels = pick_levels(load_levels(LEVELS), args.levels)
    print(f"对照 {len(levels)} 关：{'、'.join(level.level_id for level in levels)}", flush=True)

    rows = []
    started = time.time()

    for label, name, accept_equal in VARIANTS:
        solved = []
        for level in levels:
            key = zlib.crc32(level.level_id.encode("utf-8"))
            for seed in range(args.seeds):
                rng = random.Random(seed * 100003 + key)
                result = hill_climbing(level, rng, args.budget, accept_equal=accept_equal)
                rows.append({"solver": label, "level": level.level_id,
                             "seed": seed, "solved": result.solved,
                             "evaluations": result.evaluations,
                             "final_score": result.score.value})
                if result.solved:
                    solved.append(result)
        print(f"  {name:<34} 通关 {len(solved)}/{len(levels) * args.seeds}"
              f"  累计用时 {time.time() - started:.0f}s", flush=True)

    summary = {}
    for label, name, _ in VARIANTS:
        subset = [row for row in rows if row["solver"] == label]
        solved = [row for row in subset if row["solved"]]
        summary[label] = {
            "name": name,
            "runs": len(subset),
            "solved": len(solved),
            "success_rate": len(solved) / len(subset) if subset else 0.0,
            "mean_evaluations_when_solved": (
                statistics.mean(row["evaluations"] for row in solved) if solved else None),
            "median_evaluations_when_solved": (
                statistics.median(row["evaluations"] for row in solved) if solved else None),
        }

    print()
    print(f"预算 {args.budget} 次评估，每关 {args.seeds} 个种子，共 {len(levels)} 关")
    print(f"{'策略':<36}{'通关率':>10}{'通关时平均评估':>16}{'通关时中位评估':>16}")
    for label, name, _ in VARIANTS:
        s = summary[label]
        mean_eval = ("%.1f" % s["mean_evaluations_when_solved"]
                     if s["mean_evaluations_when_solved"] is not None else "-")
        median_eval = ("%.1f" % s["median_evaluations_when_solved"]
                       if s["median_evaluations_when_solved"] is not None else "-")
        print(f"{name:<36}{s['success_rate'] * 100:>9.1f}%{mean_eval:>16}{median_eval:>16}")

    payload = {"budget": args.budget, "seeds": args.seeds, "levels": len(levels),
               "elapsed_seconds": round(time.time() - started, 1),
               "summary": summary, "records": rows}
    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(f"\n写入 {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
