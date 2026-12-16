# 物理模块来源说明

本目录的两个文件来自用户自己的「二维蛋白质折叠」项目第五版，路径为
`D:\Two_Dimentional_Fold\v5\physics13.py` 与 `D:\Two_Dimentional_Fold\v5\continuous_anneal.py`。

## 搬运时的改动

只改了一行：把 `continuous_anneal.py` 里的

```python
from physics13 import Fold, Relaxer, radius_of_gyration
```

改成包内相对导入

```python
from .physics13 import Fold, Relaxer, radius_of_gyration
```

`physics13.py` 未作任何修改。除此之外两个文件与原文件逐字节一致。

## 原始文件 SHA256

| 文件 | SHA256 |
| :--- | :--- |
| `physics13.py` | `9babd1860188cad2d76df173c0e46bb44819ac1116e7a942c41c931ad831f2ec` |
| `continuous_anneal.py`（改动前） | 见 `PROVENANCE.sha256` |

## 同一来源的第三处复用

`src/folddesigner/initial.py` 里的 `random_saw_initial` 和 `config_for_length`
也来自第五版，出自 `build_multiresidue_dataset.py`，逻辑未改，只是从那个大文件里
单独抽出来并补了说明。它不在本目录下，所以没有列进上面的哈希表；
说明见该文件的模块文档。

## 这两个模块在本项目里承担什么

- `physics13.py`：13 种残基的连续力场。负责给定序列和坐标，算出能量、接触对、键交叉与碰撞检查。
- `continuous_anneal.py`：拉-释放-弛豫的模拟退火搜索。负责从初始构象出发做优化。

它们都是纯标准库实现，不依赖 numpy 或任何第三方包。本项目自己编写的是
序列空间的搜索（贪心爬山、模拟退火、随机搜索）、接触图运算、得分、关卡与游戏。
