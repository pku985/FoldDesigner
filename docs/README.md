# docs/ 目录说明

| 文件 | 内容 |
| :--- | :--- |
| `demo_session.txt` | 玩一关的完整终端输出，从初始画面到通关，可以直接贴进报告 |
| `experiment_results.json` | 求解器对比实验的汇总与逐次记录 |
| `experiment_log.txt` | 对比实验的运行日志 |
| `temperature_sweep.json` | 模拟退火的温度扫描 |
| `temperature_sweep_log.txt` | 温度扫描的运行日志 |
| `accept_equal.json` | 贪心爬山 `accept_equal` 的对照：只改这一个参数 |
| `accept_equal_log.txt` | `accept_equal` 对照的运行日志 |
| `cache_stats.json` | 评估次数与实际折叠次数的对照：每个求解器的缓存命中率 |
| `cache_stats_log.txt` | 缓存统计的运行日志 |
| `analysis_degeneracy_len6.json` | 简并度分析：长度 6、字母表 HPKR 的全部 4096 条序列 |
| `analysis_sensitivity.json` | 单点突变敏感度：12 关 98 个位置的逐位置扫描 |
| `analysis_log.txt` | 两个分析实验的运行日志 |
| `linux_rerun/` | 在 Rocky Linux 9.5 + Python 3.9.19 上重跑的整套对比：关卡文件、两个结果 JSON 和两份日志，见主 README 第五节「跨平台复核」 |

两个 JSON 的 `summary` / `by_difficulty` 字段是汇总表，`records` / `rows` 字段是逐条明细。

重新生成这些文件：

```bash
python scripts/experiment.py --budget 100 --seeds 3
python scripts/analysis.py all --levels 12
python scripts/temperature_sweep.py --seeds 2 --levels 12
python scripts/accept_equal.py --seeds 3 --levels 12
python scripts/cache_stats.py --seeds 2 --levels 12
```
