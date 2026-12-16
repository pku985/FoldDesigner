"""生成本项目的关卡数据。

关卡的目标接触图是**本机评估器**对原始序列算出来的，所以原始序列一定
能通关。这是有意为之：二维折叠项目第五版的历史数据是在虚拟机上生成的，
本机重跑退火复现不了那些记录，所以不能直接拿来当关卡答案。

用法（在项目根目录）::

    python scripts/make_levels.py

输出写到 ``data/levels.json``。生成过程完全确定：同样的参数总是生成同样的关卡。
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from folddesigner.console import force_utf8_output  # noqa: E402
from folddesigner.folding import DEFAULT_SEED  # noqa: E402
from folddesigner.levels import dump_levels, make_repair_level  # noqa: E402

# 每种难度用哪些链长、每种组合生成几关
PLAN = {
    "intro": {"lengths": (6, 8, 10), "per_length": 4},
    "standard": {"lengths": (8, 10, 12), "per_length": 4},
    "challenge": {"lengths": (10, 12), "per_length": 3},
}

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "levels.json")


def main() -> int:
    force_utf8_output()
    levels = []
    rng_seed = 1000
    for difficulty, spec in PLAN.items():
        for length in spec["lengths"]:
            for index in range(spec["per_length"]):
                rng_seed += 1
                level_id = f"{difficulty}-{length}-{index + 1}"
                level = make_repair_level(level_id, length, difficulty,
                                          rng_seed=rng_seed, fold_seed=DEFAULT_SEED)
                levels.append(level)
                print(f"{level.describe()}  被破坏位置 {list(level.broken)}")

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    dump_levels(levels, OUTPUT, note=(
        "由 scripts/make_levels.py 在本机生成；目标接触图来自本机评估器，"
        "原始序列一定能通关。折叠种子固定，重复生成结果一致。"))
    print(f"\n共生成 {len(levels)} 关，写入 {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
