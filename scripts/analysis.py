"""两个数据分析实验。

**实验一：简并度**

把某个长度、某个字母表下的**全部**序列都折叠一遍，统计：

- 有多少条序列能形成接触
- 一共出现了多少种不同的接触图
- 每种接触图被多少条序列共享（这就是"简并度"）

这回答的是反向设计最核心的问题：一个目标结构对应多少条序列。

**实验二：单点突变敏感度**

对一条序列，逐个位置换成字母表里其他的字母，看接触图变不变、得分掉多少。
这相当于生物学里的突变扫描：改了就散架的位置是关键位置。

用法（在项目根目录）::

    python scripts/analysis.py degeneracy --length 6 --alphabet HPKR
    python scripts/analysis.py sensitivity --levels 10
    python scripts/analysis.py all

结果写到 ``docs/analysis_*.json``。
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import statistics
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from folddesigner.console import force_utf8_output  # noqa: E402
from folddesigner.folding import DEFAULT_SEED, fold  # noqa: E402
from folddesigner.levels import apply_move, load_levels  # noqa: E402
from folddesigner.scoring import score  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = os.path.join(ROOT, "data", "levels.json")
DOCS = os.path.join(ROOT, "docs")


def run_degeneracy(length: int, alphabet: str, seed: int) -> dict:
    """枚举全部序列，统计接触图的简并度。"""
    started = time.time()
    total = len(alphabet) ** length
    map_counts: Counter = Counter()
    energies = []
    with_contacts = 0
    failed = 0

    for index, letters in enumerate(itertools.product(alphabet, repeat=length)):
        sequence = "".join(letters)
        result = fold(sequence, seed)
        if not result.ok:
            failed += 1
            continue
        energies.append(result.energy)
        if result.contacts:
            with_contacts += 1
        map_counts[result.contacts] += 1
        if (index + 1) % 500 == 0:
            print(f"  已折叠 {index + 1}/{total}  用时 {time.time() - started:.0f}s", flush=True)

    sizes = list(map_counts.values())
    # "无接触"也是 map_counts 里的一项，但它不是一个结构。报告简并度时
    # 必须把它单独拿出来，否则 "一共出现了多少种结构" 会多算一种，
    # 而且 "最常见的结构" 会变成 "根本没折出结构"。
    empty_sequences = map_counts.get(frozenset(), 0)
    nonempty_sizes = [count for mapping, count in map_counts.items() if mapping]
    payload = {
        "length": length,
        "alphabet": alphabet,
        "fold_seed": seed,
        "sequences_enumerated": total,
        "fold_failed": failed,
        "sequences_with_contacts": with_contacts,
        "sequences_without_contacts": empty_sequences,
        "distinct_contact_maps": len(map_counts),
        "distinct_nonempty_contact_maps": len(nonempty_sizes),
        "degeneracy_max_nonempty": max(nonempty_sizes) if nonempty_sizes else 0,
        "degeneracy_median_nonempty": statistics.median(nonempty_sizes) if nonempty_sizes else 0.0,
        "degeneracy_max": max(sizes) if sizes else 0,
        "degeneracy_min": min(sizes) if sizes else 0,
        "degeneracy_mean": statistics.mean(sizes) if sizes else 0.0,
        "degeneracy_median": statistics.median(sizes) if sizes else 0.0,
        "energy_mean": statistics.mean(energies) if energies else 0.0,
        "energy_min": min(energies) if energies else 0.0,
        "top_maps": [
            {"contacts": sorted([list(p) for p in mapping]), "sequences": count}
            for mapping, count in map_counts.most_common(10)
        ],
        "elapsed_seconds": round(time.time() - started, 1),
    }
    print(f"\n枚举 {total} 条序列，用时 {payload['elapsed_seconds']}s")
    print(f"  折叠失败 {failed} 条")
    print(f"  有接触的序列 {with_contacts} 条（{with_contacts / total * 100:.1f}%）")
    print(f"  没有接触的序列 {empty_sequences} 条（{empty_sequences / total * 100:.1f}%）")
    print(f"  不同接触图 {len(map_counts)} 种，其中非空的 {len(nonempty_sizes)} 种"
          f"（\"无接触\"本身不是一种结构）")
    print(f"  简并度（含无接触）：最大 {payload['degeneracy_max']}，"
          f"中位 {payload['degeneracy_median']:.1f}，最小 {payload['degeneracy_min']}")
    print(f"  简并度（只看非空）：最大 {payload['degeneracy_max_nonempty']}，"
          f"中位 {payload['degeneracy_median_nonempty']:.1f}")
    return payload


def run_sensitivity(levels, seed: int) -> dict:
    """对每关的原始序列做逐位置单点突变扫描。"""
    started = time.time()
    rows = []
    for level in levels:
        base = fold(level.solution, level.seed)
        base_score = score(base.contacts, level.target)
        per_position = []
        for position in range(level.length):
            changes = []
            for letter in level.alphabet:
                if letter == level.solution[position]:
                    continue
                mutated = apply_move(level.solution, position, letter)
                result = fold(mutated, level.seed)
                if not result.ok:
                    changes.append({"letter": letter, "ok": False, "delta": None,
                                    "same_map": False})
                    continue
                mutated_score = score(result.contacts, level.target)
                changes.append({
                    "letter": letter,
                    "ok": True,
                    "delta": mutated_score.value - base_score.value,
                    "same_map": result.contacts == base.contacts,
                })
            deltas = [c["delta"] for c in changes if c["ok"]]
            per_position.append({
                "position": position,
                "wild_type": level.solution[position],
                "mutations": len(changes),
                "same_map": sum(1 for c in changes if c["same_map"]),
                "mean_delta": statistics.mean(deltas) if deltas else None,
                "min_delta": min(deltas) if deltas else None,
            })
        rows.append({
            "level": level.level_id,
            "length": level.length,
            "alphabet_size": len(level.alphabet),
            "target_size": len(level.target),
            "per_position": per_position,
        })
        print(f"  完成 {level.level_id}  用时 {time.time() - started:.0f}s", flush=True)

    # 汇总：按"该位置突变后接触图保持不变的比例"给位置排序
    all_positions = [p for row in rows for p in row["per_position"]]
    unchanged_ratio = [p["same_map"] / p["mutations"] for p in all_positions if p["mutations"]]
    critical = [p for p in all_positions
                if p["mutations"] and p["same_map"] == 0]
    payload = {
        "fold_seed": seed,
        "levels": len(levels),
        "positions_scanned": len(all_positions),
        "mean_unchanged_ratio": statistics.mean(unchanged_ratio) if unchanged_ratio else 0.0,
        "critical_positions": len(critical),
        "critical_ratio": len(critical) / len(all_positions) if all_positions else 0.0,
        "elapsed_seconds": round(time.time() - started, 1),
        "rows": rows,
    }
    print(f"\n扫描 {len(all_positions)} 个位置，用时 {payload['elapsed_seconds']}s")
    print(f"  突变后接触图完全不变的平均比例 {payload['mean_unchanged_ratio'] * 100:.1f}%")
    print(f"  关键位置（任何突变都会改变接触图）{len(critical)} 个，"
          f"占 {payload['critical_ratio'] * 100:.1f}%")
    return payload


def pick_levels(levels, count: int):
    """按难度均衡地挑 count 关。

    直接取前 count 关会全是入门关，没有代表性。这里按难度分组，
    每组轮流取，直到取满。
    """
    if count >= len(levels):
        return list(levels)
    groups: dict = {}
    for level in levels:
        groups.setdefault(level.difficulty, []).append(level)
    names = sorted(groups)
    picked = []
    index = 0
    while len(picked) < count:
        added = False
        for name in names:
            if index < len(groups[name]) and len(picked) < count:
                picked.append(groups[name][index])
                added = True
        if not added:
            break
        index += 1
    return picked


def main() -> int:
    force_utf8_output()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["degeneracy", "sensitivity", "all"])
    parser.add_argument("--length", type=int, default=6)
    parser.add_argument("--alphabet", default="HPKR")
    parser.add_argument("--levels", type=int, default=12, help="敏感度实验扫描多少关")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    os.makedirs(DOCS, exist_ok=True)
    if args.mode in ("degeneracy", "all"):
        payload = run_degeneracy(args.length, args.alphabet, args.seed)
        path = os.path.join(DOCS, f"analysis_degeneracy_len{args.length}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print(f"写入 {path}\n")

    if args.mode in ("sensitivity", "all"):
        levels = pick_levels(load_levels(LEVELS), args.levels)
        print(f"敏感度实验扫描 {len(levels)} 关："
              + "、".join(level.level_id for level in levels))
        payload = run_sensitivity(levels, args.seed)
        path = os.path.join(DOCS, "analysis_sensitivity.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print(f"写入 {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
