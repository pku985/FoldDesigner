"""得分：把当前接触图和目标接触图做比较。

三个数字就够了：

- **命中**：目标里有、当前也有
- **缺失**：目标里有、当前没有
- **多余**：当前有、目标里没有

得分 = 命中 − 多余。缺失不需要单独扣分，因为它已经体现在命中数不足里；
多余必须扣分，否则"把所有残基对都接触上"就成了最优策略。

通关的条件不是得分最高，而是**完全一致**：缺失和多余都是 0。
"""

from __future__ import annotations

from dataclasses import dataclass

from .contact import ContactMap, jaccard

# 折叠失败的序列（初始弛豫后仍有键交叉或残基重叠）记成这个得分，
# 必须比任何合法折叠都差，否则求解器会偏好"算不出来"的序列。
INVALID_PENALTY = 10 ** 6


@dataclass(frozen=True)
class Score:
    hits: int
    missing: int
    extra: int
    total: int
    valid: bool = True

    @property
    def value(self) -> int:
        """得分 = 命中 − 多余。可能为负；折叠失败时是一个极小的数。"""
        if not self.valid:
            return -INVALID_PENALTY
        return self.hits - self.extra

    @property
    def perfect(self) -> bool:
        """完全一致即通关。"""
        return self.valid and self.missing == 0 and self.extra == 0

    @property
    def jaccard(self) -> float:
        return (self.hits / (self.total + self.extra)) if (self.total + self.extra) else 1.0

    def describe(self) -> str:
        if not self.valid:
            return "折叠失败（没有合法构象）"
        return (f"命中 {self.hits}/{self.total}  缺失 {self.missing}  "
                f"多余 {self.extra}  得分 {self.value}")


def score(current: ContactMap, target: ContactMap) -> Score:
    """比较当前接触图和目标接触图。

    三个数都是集合运算：命中是交集，缺失是目标减当前，多余是当前减目标。
    """
    hits = len(current & target)
    return Score(
        hits=hits,
        missing=len(target - current),
        extra=len(current - target),
        total=len(target),
    )


def best_score(contacts, target: ContactMap) -> Score:
    """在多个候选接触图里取最好的一个。

    求解器和游戏都可能同时拿到多个接触图（比如多初态重启），
    这时取得分最高的那个。得分相同取多余最少的，再相同取第一个，
    保证结果确定。
    """
    best = None
    for mapping in contacts:
        candidate = score(mapping, target)
        if best is None or (candidate.value, -candidate.extra) > (best.value, -best.extra):
            best = candidate
    if best is None:
        raise ValueError("候选接触图不能为空。")
    return best


def similarity(a: ContactMap, b: ContactMap) -> float:
    """两个接触图的 Jaccard 相似度，报告里做分布对照时用。"""
    return jaccard(a, b)
