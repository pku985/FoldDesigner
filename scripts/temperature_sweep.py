"""模拟退火的温度扫描。

主实验里模拟退火（默认起始温度 2.0）明显不如贪心爬山。得分是整数，差 1 分时
起始温度 2.0 的接受概率是 exp(-0.5)≈0.61，前三分之一预算几乎是在随机游走。
这个扫描用来确认"模拟退火输"是温度选得太热，还是它在这个预算下确实不划算。

用法（在项目根目录）::

    python scripts/temperature_sweep.py
    python scripts/temperature_sweep.py --seeds 3 --levels 18

结果写到 ``docs/temperature_sweep.json``。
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
from folddesigner.solvers import hill_climbing, simulated_annealing  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = os.path.join(ROOT, "data", "levels.json")
OUTPUT = os.path.join(ROOT, "docs", "temperature_sweep.json")

# (起始温度, 终止温度)
SCHEDULES = [(2.0, 0.1), (1.0, 0.1), (0.5, 0.1), (0.3, 0.05)]


def main() -> int:
    force_utf8_output()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--levels", type=int, default=12)
    args = parser.parse_args()

    levels = pick_levels(load_levels(LEVELS), args.levels)
    print(f"扫描 {len(levels)} 关：{'、'.join(level.level_id for level in levels)}", flush=True)

    rows = []
    started = time.time()

    def run(name, fn, label):
        solved, evaluations = [], []
        for level in levels:
            key = zlib.crc32(level.level_id.encode("utf-8"))
            for seed in range(args.seeds):
                rng = random.Random(seed * 100003 + key)
                result = fn(level, rng, args.budget)
                rows.append({"solver": label, "level": level.level_id,
                             "seed": seed, "solved": result.solved,
                             "evaluations": result.evaluations})
                if result.solved:
                    solved.append(result)
                    evaluations.append(result.evaluations)
        print(f"  {name:<22} 通关 {len(solved)}/{len(levels) * args.seeds}"
              f"  用时 {time.time() - started:.0f}s", flush=True)

    run("贪心爬山（对照）", hill_climbing, "hill")
    for t_start, t_end in SCHEDULES:
        label = f"anneal_{t_start}_{t_end}"
        run(f"模拟退火 {t_start}→{t_end}",
            lambda level, rng, budget, a=t_start, b=t_end:
                simulated_annealing(level, rng, budget, t_start=a, t_end=b),
            label)

    summary = {}
    for label in sorted({row["solver"] for row in rows}):
        subset = [row for row in rows if row["solver"] == label]
        solved = [row for row in subset if row["solved"]]
        summary[label] = {
            "runs": len(subset),
            "solved": len(solved),
            "success_rate": len(solved) / len(subset) if subset else 0.0,
            "mean_evaluations_when_solved": (
                statistics.mean(row["evaluations"] for row in solved) if solved else None),
        }

    print()
    print(f"预算 {args.budget} 次评估，每关 {args.seeds} 个种子，共 {len(levels)} 关")
    print(f"{'策略':<24}{'通关率':>10}{'通关时平均评估':>16}")
    for label in sorted(summary, key=lambda k: -summary[k]["success_rate"]):
        s = summary[label]
        mean_eval = ("%.1f" % s["mean_evaluations_when_solved"]
                     if s["mean_evaluations_when_solved"] is not None else "-")
        print(f"{label:<24}{s['success_rate'] * 100:>9.1f}%{mean_eval:>16}")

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
