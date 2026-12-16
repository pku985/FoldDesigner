# examples/ 目录说明

这里放的是**可以对照的示例输入与预期输出**：照着命令跑一遍，输出应该和这里的文件一致。

前提是同一套环境（同一个 Python 版本）——折叠链路上有多处不是精确舍入的数学函数，换 Python 版本或 C 数学库都可能让少数本来就贴着判定阈值的构象翻转（原因见主 README「局限与改进」第 2 条）。

| 文件 | 对应命令 |
| :--- | :--- |
| `list_levels.txt` | `PYTHONPATH=src python -m folddesigner.cli list` |
| `play_intro-8-1.input.txt` | 喂给 `play` 的输入：修复模式，2 步通关 |
| `play_intro-8-1.output.txt` | `PYTHONPATH=src python -m folddesigner.cli play --level intro-8-1 < examples/play_intro-8-1.input.txt` |
| `play_intro-8-1-blank.input.txt` | 喂给 `play --blank` 的输入：从零设计模式，7 步通关 |
| `play_intro-8-1-blank.output.txt` | `PYTHONPATH=src python -m folddesigner.cli play --level intro-8-1 --blank < examples/play_intro-8-1-blank.input.txt` |
| `solve_standard-10-1_anneal.txt` | `PYTHONPATH=src python -m folddesigner.cli solve --level standard-10-1 --solver anneal --budget 200` |

`solve` 不读标准输入，所以只有输出文件。`--seed` 用默认值 0。

## 重新生成

在项目根目录：

```bash
PYTHONPATH=src PYTHONIOENCODING=utf-8 python -m folddesigner.cli list > examples/list_levels.txt

PYTHONPATH=src PYTHONIOENCODING=utf-8 python -m folddesigner.cli play --level intro-8-1 \
  < examples/play_intro-8-1.input.txt > examples/play_intro-8-1.output.txt

PYTHONPATH=src PYTHONIOENCODING=utf-8 python -m folddesigner.cli play --level intro-8-1 --blank \
  < examples/play_intro-8-1-blank.input.txt > examples/play_intro-8-1-blank.output.txt

PYTHONPATH=src PYTHONIOENCODING=utf-8 python -m folddesigner.cli solve \
  --level standard-10-1 --solver anneal --budget 200 > examples/solve_standard-10-1_anneal.txt
```

## 两点说明

- 这些输出是真实运行的捕获结果，用 `PYTHONIOENCODING=utf-8` 存成 UTF-8。不加这个变量时，Windows 上重定向到文件会按本地代码页（GBK）写，文件在别的系统上打开会是乱码。直接在终端里玩不受影响。
- `play` 的输出里只有 `> ` 提示符，看不到敲进去的命令，因为输入是从文件管道进来的（终端里敲命令时命令本身会回显）。敲了什么看对应的 `.input.txt`。

## 为什么选这两关

`intro-8-1` 长度 8、只用 4 个字母、提示被破坏位置，适合人手玩，两步就能通关，适合当最小示例。

`standard-10-1` 是主 README 里用作求解器演示的那一关，用完整的 13 个字母表；模拟退火在第 107 次评估通关。
