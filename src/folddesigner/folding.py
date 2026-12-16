"""折叠评估器：给定序列和种子，算出它的接触图。

这是整个游戏的"裁判"。玩家每改一个字母，就要重新折叠一次来看结果。

**为什么固定种子就能复现**

退火过程用到两处随机：初始构象（``random_saw_initial``）和退火过程中的
移动（``run_continuous_annealing`` 内部自己建的 ``random.Random(seed)``）。
两处都用同一个整数种子，所以同一条序列、同一个种子，在同一台机器上
永远得到同一个结果。游戏的"可复现"指的就是这一点。

注意跨机器不保证：初始构象的旋转用到 ``math.cos`` / ``math.sin``，
不同操作系统的数学库最后一位可能不同，坐标会有极小差别，
经过弛豫放大后可能得到不同的折叠结果。测试里的确定性检查也只在同一台机器上成立。

**为什么要缓存**

求解器会反复评估同一条序列，缓存可以避免重复计算。缓存的键是
(序列, 种子)，所以不会影响正确性。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional, Tuple

from .contact import ContactMap, contact_map_from_pairs
from .initial import baseline_config, random_saw_initial
from .physics.continuous_anneal import ContinuousAnnealingConfig, run_continuous_annealing
from .physics.physics13 import candidate_contact_pairs, normalize_sequence

DEFAULT_SEED = 20261114


@dataclass(frozen=True)
class FoldResult:
    """一次折叠的结果。

    ``ok`` 为 False 表示这条序列在当前种子下没能得到合法构象
    （初始弛豫之后仍有键交叉或残基重叠），此时其余字段无意义。
    """

    sequence: str
    seed: int
    ok: bool
    energy: float = 0.0
    contacts: ContactMap = frozenset()
    contact_kinds: Tuple[Tuple[int, int, str], ...] = ()
    positions: Tuple[Tuple[float, float], ...] = ()
    accepted_moves: int = 0
    uphill_accepted_moves: int = 0
    # 耗时是墙钟时间，每次运行都不同，所以不参与相等比较。
    # 这样 FoldResult 的 == 才能用来判断"两次折叠结果是否完全一致"。
    duration_seconds: float = field(default=0.0, compare=False)
    error: Optional[str] = None


def _run_fold(sequence: str, seed: int) -> FoldResult:
    sequence = normalize_sequence(sequence)
    length = len(sequence)
    config = baseline_config(length)
    rng = random.Random(seed)
    positions = random_saw_initial(length, rng)
    try:
        result = run_continuous_annealing(sequence, seed, config, positions, progress=False)
    except ValueError as exc:
        # 初始弛豫后仍有键交叉或非键重叠，这条序列在这个种子下没有合法初态。
        return FoldResult(sequence=sequence, seed=seed, ok=False, error=str(exc))

    best = result["best"]
    kinds = tuple((int(i), int(j), str(kind)) for i, j, kind in best["contact_pairs"])
    return FoldResult(
        sequence=sequence,
        seed=seed,
        ok=True,
        energy=float(best["metrics"]["physical_total"]),
        contacts=contact_map_from_pairs(best["contact_pairs"]),
        contact_kinds=kinds,
        positions=tuple((float(x), float(y)) for x, y in best["positions"]),
        accepted_moves=int(result["accepted_moves"]),
        uphill_accepted_moves=int(result["uphill_accepted_moves"]),
        duration_seconds=float(result["duration_seconds"]),
    )


@lru_cache(maxsize=200000)
def _cached_fold(sequence: str, seed: int) -> FoldResult:
    return _run_fold(sequence, seed)


def fold(sequence: str, seed: int = DEFAULT_SEED) -> FoldResult:
    """折叠一条序列，返回它的接触图和能量。

    同一个 (序列, 种子) 的结果会被缓存，重复调用不会重新计算。
    """
    return _cached_fold(normalize_sequence(sequence), seed)


def fold_ensemble(sequence: str, seed: int = DEFAULT_SEED, restarts: int = 8) -> Tuple[FoldResult, ...]:
    """用多个不同种子各折叠一次，用来看"最低能构象是否唯一"。

    种子按 ``seed * 1000 + k`` 递增，这是第五版多初态搜索的约定。
    """
    if restarts < 1:
        raise ValueError("重启次数至少为 1。")
    return tuple(fold(sequence, seed * 1000 + k) for k in range(restarts))


def fold_with_config(sequence: str, seed: int, config: ContinuousAnnealingConfig) -> FoldResult:
    """用自定义退火配置折叠，不走缓存。主要给实验和测试用。"""
    sequence = normalize_sequence(sequence)
    rng = random.Random(seed)
    positions = random_saw_initial(len(sequence), rng)
    try:
        result = run_continuous_annealing(sequence, seed, config, positions, progress=False)
    except ValueError as exc:
        return FoldResult(sequence=sequence, seed=seed, ok=False, error=str(exc))
    best = result["best"]
    return FoldResult(
        sequence=sequence,
        seed=seed,
        ok=True,
        energy=float(best["metrics"]["physical_total"]),
        contacts=contact_map_from_pairs(best["contact_pairs"]),
        contact_kinds=tuple((int(i), int(j), str(k)) for i, j, k in best["contact_pairs"]),
        positions=tuple((float(x), float(y)) for x, y in best["positions"]),
        accepted_moves=int(result["accepted_moves"]),
        uphill_accepted_moves=int(result["uphill_accepted_moves"]),
        duration_seconds=float(result["duration_seconds"]),
    )


def candidate_pairs(sequence: str) -> ContactMap:
    """这条序列里"有可能形成吸引接触"的残基对。

    不是所有残基对都能接触：带同种电荷的互相排斥，含 F 的对被空间排斥，
    类别不同的对也不吸引。这个集合是关卡目标的合法性依据——
    目标里的每一对都必须在这里面，否则这一关无解。
    """
    return contact_map_from_pairs(candidate_contact_pairs(normalize_sequence(sequence)))


def clear_cache() -> None:
    """清空折叠缓存，测试里用来确认结果不是缓存出来的。"""
    _cached_fold.cache_clear()
