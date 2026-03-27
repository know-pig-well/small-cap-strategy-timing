# 微盘股择时策略研究框架

一个用于探索 A 股微盘股择时信号的回测框架，支持自定义持仓信号并输出年化收益、Sharpe、最大回撤等指标。

## 项目结构

```
├── backtest.py          # 回测框架（核心）
├── program.md           # 实验指南（供 AI agent 使用）
├── 满仓策略回测报告/     # 策略持仓数据（Excel）
└── results/             # 实验脚本与结果记录
```

## 快速开始

依赖：`pandas`、`numpy`、`quantstats`、`openpyxl`

```python
from backtest import load_data, backtest, baseline, compare

df = load_data()
n = len(df)

# Baseline：全程持有
baseline()

# 自定义信号：过去5日收益为正则持有
returns = df['daily_return'].values
hold_flags = [i < 5 or returns[i-5:i].mean() > 0 for i in range(n)]
compare(hold_flags)
```

## 回测接口

| 函数 | 说明 |
|------|------|
| `load_data()` | 加载策略持仓数据，返回 DataFrame |
| `load_index_data(code)` | 加载指数日线数据（沪深300、中证1000 等） |
| `backtest(hold_flags)` | 传入每日持仓信号，返回绩效指标 |
| `baseline()` | 全程持有的基准指标 |
| `compare(hold_flags)` | 对比自定义策略与基准 |

`backtest` 返回值包含：`annual_return`、`sharpe`、`max_drawdown`、`calmar`、`volatility`、`win_rate`、`total_return`、`returns`。

## Baseline 参考指标

数据区间：2019-01-02 ~ 2026-03-19（约 1747 个交易日）

| 指标 | 值 |
|------|----|
| 年化收益 | 54.36% |
| Sharpe | 1.6993 |
| 最大回撤 | -35.93% |

## 研究目标

在不显著增加最大回撤的前提下，通过择时信号提升 Sharpe 比率。`results/` 目录下记录了历次实验的信号脚本和结果。
