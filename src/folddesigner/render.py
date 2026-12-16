"""把接触图和构象画成字符图，方便在终端里看，也方便截图。

两种图：

- **接触矩阵**：上三角矩阵，行列都是残基位置。``#`` 表示命中，
  ``T`` 表示目标有而当前没有，``x`` 表示当前有而目标没有，``.`` 表示空。
- **构象图**：把连续坐标四舍五入到整数格点，画出每个残基落在哪一格。
  键长是 1，所以四舍五入后大致就是一条格点路径；偶尔两个残基会落进
  同一格，这时在那一格里并排显示两个字母，挤进三个以上才只显示前两个
  并在图下给出提示。
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence, Tuple

from .contact import ContactMap


def render_contact_matrix(current: ContactMap, target: ContactMap, length: int) -> str:
    """画接触矩阵。行是残基 i，列是残基 j，只画 i < j 的上三角。"""
    lines = []
    header = "     " + "".join(f"{j % 10}" for j in range(length))
    lines.append(header)
    for i in range(length):
        row = [f"{i:>3}  "]
        for j in range(length):
            if j <= i:
                row.append(" ")
                continue
            in_current = (i, j) in current
            in_target = (i, j) in target
            if in_current and in_target:
                row.append("#")
            elif in_target:
                row.append("T")
            elif in_current:
                row.append("x")
            else:
                row.append(".")
        lines.append("".join(row))
    lines.append("")
    lines.append("图例: # 命中   T 目标有当前无   x 当前有目标无   . 无")
    return "\n".join(lines)


def render_conformation(sequence: str, positions: Sequence[Tuple[float, float]],
                        contacts: Iterable[Tuple[int, int]] = ()) -> str:
    """画构象。每个残基用它的字母表示，接触对用同一行下方的说明列出。

    坐标四舍五入到整数格点。键长是 1，所以大多数时候相邻残基会落在相邻格子里。
    偶尔两个残基会落进同一格，这时同一格里并排显示它们的字母（最多两个，
    再多就只显示前两个并给出提示）。
    """
    if len(positions) != len(sequence):
        raise ValueError("坐标数量必须与序列长度一致。")

    cells: Dict[Tuple[int, int], List[str]] = {}
    for index, (x, y) in enumerate(positions):
        key = (round(x), round(y))
        cells.setdefault(key, []).append(sequence[index])

    xs = [key[0] for key in cells]
    ys = [key[1] for key in cells]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    crowded = sum(1 for letters in cells.values() if len(letters) > 2)

    lines = []
    for y in range(max_y, min_y - 1, -1):
        row = []
        for x in range(min_x, max_x + 1):
            letters = cells.get((x, y))
            if not letters:
                row.append("   ")
            else:
                row.append("".join(letters[:2]).ljust(3))
        lines.append("".join(row).rstrip())

    lines.append("")
    lines.append("下标: " + " ".join(f"{i}:{c}" for i, c in enumerate(sequence)))
    contact_list: List[str] = [f"({i},{j})" for i, j in sorted(contacts)]
    lines.append("接触: " + (" ".join(contact_list) if contact_list else "（无）"))
    if crowded:
        lines.append(f"注意: 有 {crowded} 个格子挤进了三个以上残基，只显示前两个。")
    return "\n".join(lines)


def render_sequence(sequence: str, broken: Sequence[int] = (),
                    highlight: Sequence[int] = ()) -> str:
    """把序列写成带下标的一行，被破坏的位置加方括号。"""
    broken_set = set(broken)
    highlight_set = set(highlight)
    parts = []
    for index, letter in enumerate(sequence):
        if index in highlight_set:
            parts.append(f"[{letter}]")
        elif index in broken_set:
            parts.append(f"<{letter}>")
        else:
            parts.append(f" {letter} ")
    return "".join(parts)


def render_index_row(length: int) -> str:
    """下标行，和 render_sequence 对齐。"""
    return "".join(f" {i % 10} " for i in range(length))
