"""FoldDesigner：二维连续力场上的蛋白质序列反向设计小游戏。

顶层只导出最常用的几个名字，详细说明见各模块文档。
"""

from .contact import ContactMap, contact_map_from_pairs, format_pairs, jaccard
from .folding import DEFAULT_SEED, FoldResult, fold
from .levels import Level, make_repair_level
from .scoring import Score, score

__all__ = [
    "ContactMap",
    "contact_map_from_pairs",
    "format_pairs",
    "jaccard",
    "DEFAULT_SEED",
    "FoldResult",
    "fold",
    "Level",
    "make_repair_level",
    "Score",
    "score",
]
