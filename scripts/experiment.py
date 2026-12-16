"""三种求解器的对比实验。

对每个关卡、每个求解器、每个随机种子各跑一次，统计：

- 通关率
- 通关时平均用了多少次评估
- 没通关时的最终得分

三种求解器用**同样的评估次数预算**，这样比较才公平。

用法（在项目根目录）::

    python scripts/experiment.py --budget 150 --seeds 3
    python scripts/experiment.py --budget 150 --seeds 3 --difficulty intro

结果写到 ``docs/experiment_results.json``，同时在终端打印汇总表。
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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from folddesigner.console import force_utf8_output  # noqa: E402
from folddesigner.levels import load_levels  # noqa: E402
from folddesigner.solvers import SOLVER_NAMES, SOLVERS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = os.path.join(ROOT, "data", "levels.json")
OUTPUT = os.path.join(ROOT, "docs", "experiment_results.json")


def main() -> int:
    force_utf8_output()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--budget", type=int, default=150, help="每次求解最多评估多少次")
    parser.add_argument("--seeds", type=int, default=3, help="每个关卡每个求解器跑几个随机种子")
    parser.add_argument("--difficulty", default=None, choices=["intro", "standard", "challenge"])
    parser.add_argument("--limit", type=int, default=None, help="只跑前几关")
    parser.add_argument("--output", default=OUTPUT)
    args = parser.parse_args()

    levels = load_levels(LEVELS)
    if args.difficulty:
        levels = [level for level in levels if level.difficulty == args.difficulty]
    if args.limit:
        levels = levels[:args.limit]

    records = []
    started = time.time()
    for level in levels:
        for solver in sorted(SOLVERS):
            for seed in range(args.seeds):
                # 用 crc32 而不是内置 hash：内置 hash 每次启动都会变，实验就没法复现
                level_key = zlib.crc32(level.level_id.encode("utf-8"))
                rng = random.Random(seed * 100003 + level_key)
                result = SOLVERS[solver](level, rng, args.budget)
                records.append({
                    "level": level.level_id,
                    "difficulty": level.difficulty,
                    "length": level.length,
                    "solver": solver,
                    "seed": seed,
                    "solved": result.solved,
                    "evaluations": result.evaluations,
                    "final_score": result.score.value,
                    "target_size": len(level.target),
                })
        print(f"完成 {level.level_id}  累计用时 {time.time() - started:.0f}s", flush=True)

    summary = {}
    for solver in sorted(SOLVERS):
        rows = [r for r in records if r["solver"] == solver]
        solved = [r for r in rows if r["solved"]]
        summary[solver] = {
            "name": SOLVER_NAMES[solver],
            "runs": len(rows),
            "solved": len(solved),
            "success_rate": len(solved) / len(rows) if rows else 0.0,
            "mean_evaluations_when_solved": (
                statistics.mean(r["evaluations"] for r in solved) if solved else None),
            "median_evaluations_when_solved": (
                statistics.median(r["evaluations"] for r in solved) if solved else None),
            "mean_final_score": statistics.mean(r["final_score"] for r in rows) if rows else 0.0,
        }

    print()
    print(f"预算 {args.budget} 次评估，每关每求解器 {args.seeds} 个种子，共 {len(levels)} 关")
    _print_table(summary, sorted(SOLVERS))

    by_difficulty = {}
    for difficulty in sorted({r["difficulty"] for r in records}):
        sub = {}
        for solver in sorted(SOLVERS):
            rows = [r for r in records if r["solver"] == solver and r["difficulty"] == difficulty]
            solved = [r for r in rows if r["solved"]]
            sub[solver] = {
                "name": SOLVER_NAMES[solver],
                "runs": len(rows),
                "solved": len(solved),
                "success_rate": len(solved) / len(rows) if rows else 0.0,
                "mean_evaluations_when_solved": (
                    statistics.mean(r["evaluations"] for r in solved) if solved else None),
                "median_evaluations_when_solved": (
                    statistics.median(r["evaluations"] for r in solved) if solved else None),
                "mean_final_score": statistics.mean(r["final_score"] for r in rows) if rows else 0.0,
            }
        by_difficulty[difficulty] = sub
        print(f"\n难度 {difficulty}")
        _print_table(sub, sorted(SOLVERS))

    payload = {
        "budget": args.budget,
        "seeds": args.seeds,
        "levels": len(levels),
        "elapsed_seconds": round(time.time() - started, 1),
        "summary": summary,
        "by_difficulty": by_difficulty,
        "records": records,
    }
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(f"\n详细结果写入 {args.output}")
    return 0


def _print_table(summary, order) -> None:
    print(f"{'求解器':<10}{'通关率':>10}{'通关时平均评估':>16}{'通关时中位评估':>16}{'平均最终得分':>14}")
    for solver in order:
        s = summary[solver]
        mean_eval = ("%.1f" % s["mean_evaluations_when_solved"]
                     if s["mean_evaluations_when_solved"] is not None else "-")
        median_eval = ("%.1f" % s["median_evaluations_when_solved"]
                       if s["median_evaluations_when_solved"] is not None else "-")
        print(f"{s['name']:<10}{s['success_rate'] * 100:>9.1f}%{mean_eval:>16}"
              f"{median_eval:>16}{s['mean_final_score']:>14.2f}")


if __name__ == "__main__":
    raise SystemExit(main())
