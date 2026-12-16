"""三种自动求解器：在序列空间里找能折叠出目标接触图的序列。

它们共用同一个"评估"动作：把一条候选序列折叠一次，和目标比较得分。
为了公平比较，三种求解器都用**评估次数**作为预算，而不是步数。

评估次数只是预算单位，不等于实际计算开销：``fold`` 带缓存，命中缓存的
评估不会重新折叠，而爬山和退火反复评估相似序列，命中率明显高于随机搜索。
实测数字见 README 第五节「评估次数与实际计算开销」。

| 求解器 | 邻居 | 接受规则 |
| :--- | :--- | :--- |
| 随机搜索 | 整条序列重新随机 | 只记录最好的 |
| 贪心爬山 | 随机改一个位置 | 只接受严格更好的 |
| 模拟退火 | 随机改一个位置 | 更好就接受，更差按温度概率接受 |

模拟退火的温度从 t_start 几何下降到 t_end，用掉全部预算时降到 t_end。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable, List

from .folding import fold
from .levels import Level, apply_move
from .scoring import Score, score


@dataclass
class SolveResult:
    """一次求解的结果。"""

    solver: str
    solved: bool
    sequence: str
    score: Score
    evaluations: int
    # 每次评估之后"目前最好"的得分，用来看收敛过程
    history: List[int] = field(default_factory=list)

    def describe(self) -> str:
        status = "通关" if self.solved else "未通关"
        return (f"{self.solver}: {status}  评估 {self.evaluations} 次  "
                f"最终 {self.score.describe()}")


def _make_evaluator(target, seed) -> Callable[[str], Score]:
    def evaluate(sequence: str) -> Score:
        result = fold(sequence, seed)
        if not result.ok:
            # 这条序列在这个种子下没有合法构象，记成极差的得分
            return Score(hits=0, missing=len(target), extra=0,
                         total=len(target), valid=False)
        return score(result.contacts, target)
    return evaluate


def _mutate(sequence: str, alphabet: str, rng: random.Random) -> str:
    """随机挑一个位置，换成字母表里不同的字母。"""
    position = rng.randrange(len(sequence))
    choices = [c for c in alphabet if c != sequence[position]]
    return apply_move(sequence, position, rng.choice(choices))


def random_search(level: Level, rng: random.Random, budget: int) -> SolveResult:
    """每次整条重新随机，看能不能撞上。"""
    evaluate = _make_evaluator(level.target, level.seed)
    best_sequence = level.start
    best = evaluate(best_sequence)
    history = [best.value]
    evaluations = 1
    while evaluations < budget and not best.perfect:
        candidate = "".join(rng.choice(level.alphabet) for _ in range(level.length))
        current = evaluate(candidate)
        evaluations += 1
        if current.value > best.value:
            best, best_sequence = current, candidate
        history.append(best.value)
    return SolveResult("随机搜索", best.perfect, best_sequence, best, evaluations, history)


def hill_climbing(level: Level, rng: random.Random, budget: int,
                  accept_equal: bool = False) -> SolveResult:
    """从起始序列出发，每次随机改一个位置，只接受更好的。

    ``accept_equal=True`` 时也接受得分相同的邻居，可以在平台上横向移动。
    """
    evaluate = _make_evaluator(level.target, level.seed)
    current_sequence = level.start
    current = evaluate(current_sequence)
    best_sequence, best = current_sequence, current
    history = [current.value]
    evaluations = 1
    while evaluations < budget and not best.perfect:
        candidate = _mutate(current_sequence, level.alphabet, rng)
        candidate_score = evaluate(candidate)
        evaluations += 1
        improved = candidate_score.value > current.value
        sideways = accept_equal and candidate_score.value == current.value
        if improved or sideways:
            current_sequence, current = candidate, candidate_score
            if current.value > best.value:
                best_sequence, best = current_sequence, current
        history.append(best.value)
    return SolveResult("贪心爬山", best.perfect, best_sequence, best, evaluations, history)


def simulated_annealing(level: Level, rng: random.Random, budget: int,
                        t_start: float = 2.0, t_end: float = 0.1) -> SolveResult:
    """和爬山一样随机改一个位置，但更差的邻居按温度概率接受。

    接受概率是 exp(差值 / 温度)。温度高时经常接受更差的解（跳出局部最优），
    温度低时接近贪心爬山。
    """
    if t_start <= 0 or t_end <= 0:
        raise ValueError("温度必须大于 0。")
    evaluate = _make_evaluator(level.target, level.seed)
    current_sequence = level.start
    current = evaluate(current_sequence)
    best_sequence, best = current_sequence, current
    history = [current.value]
    evaluations = 1
    while evaluations < budget and not best.perfect:
        progress = evaluations / max(1, budget - 1)
        temperature = t_start * (t_end / t_start) ** progress
        candidate = _mutate(current_sequence, level.alphabet, rng)
        candidate_score = evaluate(candidate)
        evaluations += 1
        delta = candidate_score.value - current.value
        if delta >= 0 or rng.random() < math.exp(delta / temperature):
            current_sequence, current = candidate, candidate_score
            if current.value > best.value:
                best_sequence, best = current_sequence, current
        history.append(best.value)
    return SolveResult("模拟退火", best.perfect, best_sequence, best, evaluations, history)


SOLVERS = {
    "random": random_search,
    "hill": hill_climbing,
    "anneal": simulated_annealing,
}

SOLVER_NAMES = {"random": "随机搜索", "hill": "贪心爬山", "anneal": "模拟退火"}


def solve(level: Level, solver: str, rng: random.Random, budget: int,
          **kwargs) -> SolveResult:
    """按名字调用求解器。"""
    if solver not in SOLVERS:
        raise ValueError(f"未知求解器：{solver}，可选 {sorted(SOLVERS)}")
    return SOLVERS[solver](level, rng, budget, **kwargs)
