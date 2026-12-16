"""初始构象与按长度缩放的退火配置。

两个函数都来自二维折叠项目第五版 ``build_multiresidue_dataset.py``，逻辑未改，
只是从那个大文件里单独抽出来，并补上了说明。

- ``random_saw_initial``：在方格点上随机走一条自回避路径，再整体旋转一个随机角度。
  这样做保证初始构象没有重叠、没有交叉，是"安全初态"。
- ``config_for_length``：链越长，弛豫迭代次数越多，但最多放大到 2 倍。
"""

from __future__ import annotations

import math
import random
from dataclasses import asdict
from typing import List

from .physics.continuous_anneal import ContinuousAnnealingConfig

DIRECTIONS = ((1, 0), (-1, 0), (0, 1), (0, -1))
MAX_ATTEMPTS = 500


def random_saw_initial(length: int, rng: random.Random) -> List[List[float]]:
    """在方格点上生成一条长度为 length 的自回避路径，再刚性旋转。

    自回避（self-avoiding）的意思是路径不能踩到已经走过的格点。
    先在整数格点上走，是为了保证相邻残基的距离恰好是 1 且互不重叠；
    再乘以一个随机旋转矩阵，得到连续的二维坐标。

    旋转会用到 ``math.cos`` 和 ``math.sin``。这两个函数不是精确舍入的，
    换一个 C 数学库或换一个 CPython 版本都可能让结果差若干 ulp，
    同样的种子在不同环境里生成的坐标因此可能有极小差别。这是本项目把
    "固定种子即可复现"限定在同一套环境内的原因之一；整条链路上还有别的
    同类函数，见 README「局限与改进」第 2 条。
    """
    for _ in range(MAX_ATTEMPTS):
        path = [(0, 0)]
        occupied = {(0, 0)}
        stuck = False
        while len(path) < length:
            x, y = path[-1]
            free = [(x + dx, y + dy) for dx, dy in DIRECTIONS
                    if (x + dx, y + dy) not in occupied]
            if not free:
                stuck = True
                break
            next_point = rng.choice(free)
            occupied.add(next_point)
            path.append(next_point)
        if stuck:
            continue
        angle = rng.uniform(0.0, 2.0 * math.pi)
        cosine, sine = math.cos(angle), math.sin(angle)
        return [[x * cosine - y * sine, x * sine + y * cosine] for x, y in path]
    raise RuntimeError(f"在 {MAX_ATTEMPTS} 次尝试内没能生成 {length} 长的自回避路径。")


def config_for_length(config: ContinuousAnnealingConfig, length: int,
                      relaxation_cap: float = 2.0) -> ContinuousAnnealingConfig:
    """按链长放大弛豫迭代次数，最多放大到 relaxation_cap 倍。

    链越长，局部弛豫需要更多步才能收敛，所以迭代次数按 length/8 放大；
    但放得太大没有意义，因此封顶。倍数至少为 1。
    """
    if length < 2:
        raise ValueError("序列长度至少为 2。")
    if relaxation_cap < 1.0:
        raise ValueError("relaxation_cap 不能小于 1。")
    factor = max(1.0, min(relaxation_cap, length / 8.0))
    scaled = asdict(config)
    scaled["initial_relax_iterations"] = round(config.initial_relax_iterations * factor)
    scaled["relax_iterations"] = round(config.relax_iterations * factor)
    return ContinuousAnnealingConfig(**scaled)


def baseline_config(length: int) -> ContinuousAnnealingConfig:
    """本项目统一使用的退火配置：默认配置按长度缩放。"""
    return config_for_length(ContinuousAnnealingConfig(), length)
