"""接触图：把"哪些残基对在折叠后相互吸引接触"表示成一个不可变集合。

接触图是本项目的核心数据结构。它满足三个性质：

1. **无序**：接触 (3, 5) 和 (5, 3) 是同一件事，所以统一存成 i < j 的二元组。
2. **可哈希**：用 frozenset 存，可以直接放进字典当键，用来判断两个接触图
   是否相同、去重、计数。
3. **可做集合运算**：命中、缺失、多余都能用交集、差集直接算出来。

接触图的来源是物理模块的 ``Fold.contact_pairs()``，它返回的是
``(i, j, kind)`` 三元组，kind 标明接触类型（hydrophobic / polar / charge）。
本模块只保留 (i, j)，因为游戏的比较只看"接触了没有"，不看类型。
"""

from __future__ import annotations

from typing import Iterable, Sequence, Tuple

# 接触图 = 一组满足 i < j 的 (i, j) 二元组
ContactMap = frozenset

Pair = Tuple[int, int]


def normalize_pair(i: int, j: int) -> Pair:
    """把一对下标整理成 i < j 的规范形式。

    接触是无序的：第 3 位和第 5 位接触，等价于第 5 位和第 3 位接触。
    统一成小号在前，接触图才能用集合比较。
    """
    if i == j:
        raise ValueError(f"残基不能和自己接触：{i}")
    return (i, j) if i < j else (j, i)


def contact_map_from_pairs(pairs: Iterable[Sequence]) -> ContactMap:
    """从物理模块返回的 (i, j, kind) 序列或 (i, j) 序列建立接触图。

    重复的接触对会被自动去重，这是 frozenset 的性质。
    """
    result = set()
    for pair in pairs:
        result.add(normalize_pair(int(pair[0]), int(pair[1])))
    return frozenset(result)


def format_pairs(mapping: ContactMap) -> str:
    """把接触图写成便于阅读的一行，例如 ``(1,5) (2,6) (3,9)``。

    排序是为了让同一个接触图总是打印成同一个样子，方便比较和截图。
    """
    if not mapping:
        return "（无接触）"
    return " ".join(f"({i},{j})" for i, j in sorted(mapping))


def jaccard(a: ContactMap, b: ContactMap) -> float:
    """两个接触图的 Jaccard 相似度：交集大小除以并集大小。

    两个都为空时定义为 1.0（完全一致）。
    """
    union = len(a | b)
    if union == 0:
        return 1.0
    return len(a & b) / union


def contact_count_by_kind(pairs: Iterable[Sequence]) -> dict:
    """按接触类型统计个数，用于报告里的分布分析。"""
    counts: dict = {}
    for pair in pairs:
        kind = pair[2] if len(pair) > 2 else "unknown"
        counts[kind] = counts.get(kind, 0) + 1
    return counts
