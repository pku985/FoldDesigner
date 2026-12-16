"""关卡：修复模式。

一关的来历是这样的：先随机生成一条序列，用固定种子折叠它，
把得到的接触图当作**目标**；然后随机把其中几个位置的字母换成别的，
得到**起始序列**。玩家的任务是把起始序列改回能折叠出目标接触图的样子。

关键点：目标接触图是本机评估器对原始序列算出来的，所以**原始序列一定能通关**。
这保证了每一关都有解。

难度由三件事控制：

- 字母表大小：可用的字母越少，猜对的概率越高
- 突变个数：要改回的位置越多，越难
- 是否提示位置：入门关直接标出被改的位置，标准关不标
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from .contact import ContactMap, contact_map_from_pairs, format_pairs
from .folding import DEFAULT_SEED, candidate_pairs, fold
from .physics.physics13 import LETTERS, normalize_sequence

# 入门关只用四个字母：两个疏水、两个极性，足够形成接触但选择少
INTRO_ALPHABET = "HPKR"

DIFFICULTIES: Dict[str, Dict] = {
    # 入门：字母少、位置可见、突变少，适合人手玩
    "intro": {"alphabet": INTRO_ALPHABET, "mutations": (1, 2), "reveal": True, "slack": 3},
    # 标准：字母表扩到 13 个，但仍然标出被破坏的位置，人手还能玩
    "standard": {"alphabet": LETTERS, "mutations": (2, 3), "reveal": True, "slack": 4},
    # 挑战：不标位置，主要靠求解器演示
    "challenge": {"alphabet": LETTERS, "mutations": (4, 5), "reveal": False, "slack": 5},
}

MAX_LEVEL_ATTEMPTS = 200


@dataclass(frozen=True)
class Level:
    """一关的全部信息。"""

    level_id: str
    difficulty: str
    length: int
    alphabet: str
    seed: int
    target: ContactMap
    solution: str
    start: str
    broken: Tuple[int, ...]
    reveal: bool
    max_steps: int

    def describe(self) -> str:
        return (f"关卡 {self.level_id}（{self.difficulty}）长度 {self.length}  "
                f"目标接触 {len(self.target)} 对  可用字母 {self.alphabet}  "
                f"步数上限 {self.max_steps}")

    def to_dict(self) -> Dict:
        return {
            "level_id": self.level_id,
            "difficulty": self.difficulty,
            "length": self.length,
            "alphabet": self.alphabet,
            "seed": self.seed,
            "target": sorted([list(pair) for pair in self.target]),
            "solution": self.solution,
            "start": self.start,
            "broken": list(self.broken),
            "reveal": self.reveal,
            "max_steps": self.max_steps,
        }

    @staticmethod
    def from_dict(data: Dict) -> "Level":
        return Level(
            level_id=str(data["level_id"]),
            difficulty=str(data["difficulty"]),
            length=int(data["length"]),
            alphabet=str(data["alphabet"]),
            seed=int(data["seed"]),
            target=contact_map_from_pairs(data["target"]),
            solution=str(data["solution"]),
            start=str(data["start"]),
            broken=tuple(int(i) for i in data["broken"]),
            reveal=bool(data["reveal"]),
            max_steps=int(data["max_steps"]),
        )


def random_sequence(length: int, alphabet: str, rng: random.Random) -> str:
    """从字母表里随机取 length 个字母。"""
    if length < 2:
        raise ValueError("序列长度至少为 2。")
    return "".join(rng.choice(alphabet) for _ in range(length))


def apply_move(sequence: str, position: int, letter: str) -> str:
    """把序列第 position 位（从 0 数）改成 letter，返回新序列。"""
    if not 0 <= position < len(sequence):
        raise ValueError(f"位置越界：{position}，序列长度 {len(sequence)}")
    letter = letter.upper()
    if letter not in LETTERS:
        raise ValueError(f"未知字母：{letter}")
    return sequence[:position] + letter + sequence[position + 1:]


def _break_sequence(sequence: str, positions: Sequence[int], alphabet: str,
                    rng: random.Random) -> str:
    """把指定位置改成字母表里**不同**的字母。"""
    letters = list(sequence)
    for position in positions:
        choices = [c for c in alphabet if c != letters[position]]
        if not choices:
            raise ValueError("字母表太小，无法突变。")
        letters[position] = rng.choice(choices)
    return "".join(letters)


def minimum_target_size(length: int) -> int:
    """目标接触数的下限。

    目标只有一对接触的关卡太容易——随机搜索都可能撞上，区分不出求解器的高下。
    下限随链长增长：长度 6～10 至少 2 对，长度 12 至少 3 对。
    """
    return max(2, length // 4)


def make_repair_level(level_id: str, length: int, difficulty: str,
                      rng_seed: int, fold_seed: int = DEFAULT_SEED) -> Level:
    """生成一关。

    步骤：随机生成序列 → 折叠得到目标 → 随机突变若干位置 → 确认起始序列
    确实被破坏了（折叠结果和目标不一样）→ 返回。

    如果随机出来的序列没有形成足够的接触，或者突变后结构没变，就换一个序列重试。
    """
    if difficulty not in DIFFICULTIES:
        raise ValueError(f"未知难度：{difficulty}，可选 {sorted(DIFFICULTIES)}")
    spec = DIFFICULTIES[difficulty]
    alphabet = spec["alphabet"]
    rng = random.Random(rng_seed)
    min_target = minimum_target_size(length)

    for _ in range(MAX_LEVEL_ATTEMPTS):
        solution = random_sequence(length, alphabet, rng)
        folded = fold(solution, fold_seed)
        if not folded.ok or len(folded.contacts) < min_target:
            continue
        target = folded.contacts
        # 目标里的每一对都必须是这条序列可能形成吸引接触的残基对，
        # 否则这一关在物理上无解。
        if not target <= candidate_pairs(solution):
            continue

        low, high = spec["mutations"]
        count = min(rng.randint(low, high), length)
        positions = sorted(rng.sample(range(length), count))
        start = _break_sequence(solution, positions, alphabet, rng)

        started = fold(start, fold_seed)
        if not started.ok:
            continue
        if started.contacts == target:
            # 突变没有破坏结构，这一关不用玩，重来
            continue

        return Level(
            level_id=level_id,
            difficulty=difficulty,
            length=length,
            alphabet=alphabet,
            seed=fold_seed,
            target=target,
            solution=solution,
            start=start,
            broken=tuple(positions),
            reveal=bool(spec["reveal"]),
            max_steps=count + int(spec["slack"]),
        )

    raise RuntimeError(f"在 {MAX_LEVEL_ATTEMPTS} 次尝试内没能生成关卡 {level_id}。")


def load_levels(path: str) -> List[Level]:
    """从 JSON 文件读入关卡列表。"""
    import json

    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return [Level.from_dict(item) for item in data["levels"]]


def dump_levels(levels: Sequence[Level], path: str, note: str = "") -> None:
    """把关卡列表写成 JSON 文件。"""
    import json

    payload = {
        "note": note,
        "count": len(levels),
        "levels": [level.to_dict() for level in levels],
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def render_target(level: Level) -> str:
    """把目标接触图写成一行文字。"""
    return format_pairs(level.target)
