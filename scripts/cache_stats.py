"""量化"评估次数"和实际折叠次数的差别。

三种求解器都按评估次数计预算，但 ``fold`` 带 (序列, 种子) 缓存：命中缓存的
评估不会重新折叠。所以同样的预算下，三种求解器的实际计算开销并不相等。

这个脚本按 ``experiment.py`` 的顺序（每关、每求解器、每种子）跑一遍，
每个求解器开始前清空缓存，在运行前后读 ``fold`` 的缓存计数，得到每个求解器的
评估次数、实际折叠次数（未命中）、缓存命中率和实际用时。

用法（在项目根目录）::

    python scripts/cache_stats.py
    python scripts/cache_stats.py --seeds 3 --levels 30

结果写到 ``docs/cache_stats.json``。
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from analysis import pick_levels  # noqa: E402
from folddesigner.console import force_utf8_output  # noqa: E402
from folddesigner.folding import cache_info, clear_cache  # noqa: E402
from folddesigner.levels import load_levels  # noqa: E402
from folddesigner.solvers import SOLVER_NAMES, SOLVERS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = os.path.join(ROOT, "data", "levels.json")
OUTPUT = os.path.join(ROOT, "docs", "cache_stats.json")


def main() -> int:
    force_utf8_output()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--levels", type=int, default=12)
    args = parser.parse_args()

    levels = pick_levels(load_levels(LEVELS), args.levels)
    print(f"统计 {len(levels)} 关：{'、'.join(level.level_id for level in levels)}", flush=True)

    summary = {}
    for solver in sorted(SOLVERS):
        clear_cache()
        before = cache_info()
        started = time.time()
        evaluations = 0
        solved = 0
        for level in levels:
            key = zlib.crc32(level.level_id.encode("utf-8"))
            for seed in range(args.seeds):
                rng = random.Random(seed * 100003 + key)
                result = SOLVERS[solver](level, rng, args.budget)
                evaluations += result.evaluations
                solved += int(result.solved)
        elapsed = time.time() - started
        after = cache_info()
        hits = after["hits"] - before["hits"]
        misses = after["misses"] - before["misses"]
        summary[solver] = {
            "name": SOLVER_NAMES[solver],
            "runs": len(levels) * args.seeds,
            "solved": solved,
            "evaluations": evaluations,
            "folds": misses,
            "cache_hits": hits,
            "hit_rate": hits / (hits + misses) if (hits + misses) else 0.0,
            "elapsed_seconds": round(elapsed, 1),
        }
        print(f"  {SOLVER_NAMES[solver]:<8} 评估 {evaluations:>6}  实际折叠 {misses:>6}  "
              f"命中 {hits:>6}  用时 {elapsed:.0f}s", flush=True)

    print()
    print(f"预算 {args.budget} 次评估，每关 {args.seeds} 个种子，共 {len(levels)} 关")
    print(f"{'求解器':<10}{'评估次数':>10}{'实际折叠':>10}{'缓存命中率':>12}{'用时（秒）':>12}")
    for solver in sorted(SOLVERS):
        s = summary[solver]
        print(f"{s['name']:<10}{s['evaluations']:>10}{s['folds']:>10}"
              f"{s['hit_rate'] * 100:>11.1f}%{s['elapsed_seconds']:>12.1f}")

    payload = {"budget": args.budget, "seeds": args.seeds, "levels": len(levels),
               "note": "每个求解器开始前清空缓存，所以三个求解器互不共享缓存。",
               "summary": summary}
    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(f"\n写入 {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
