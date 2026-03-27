# 择时信号自动研究

这是一个让 agent 自主探索微盘股策略择时信号的实验框架。

## 初始化

开始新一轮实验前，完成以下步骤：

1. **确定实验标签**：根据日期提议一个标签（如 `mar19`），确保 `results/` 下没有同名子目录。
2. **创建实验目录**：`mkdir results/<tag>`，所有本轮产出都放在这里。
3. **读取上下文文件**：
   - `backtest.py` — 回测框架，**只读，不得修改**。
   - `回测报告_2026-03-20.xlsx` — 原始数据来源，**只读**。
   - `results/` — 浏览已有实验记录，特别是 `results/mar19/results.tsv`。
4. **初始化记录文件**：在 `results/<tag>/` 下创建 `results.tsv`，写入表头（见下方格式）。
5. **确认后开始**：确认以上步骤完成，进入实验循环。

## 继承历史实验结论

**开始新实验前，必须先阅读 `results/mar19/results.tsv`**，该文件记录了大量已验证的实验结论：

- **结论是有效的**：所有 `keep`/`discard` 判断均基于真实回测，逻辑上可信。
- **数据区间可能已过时**：历史实验使用的是旧版数据（2020-01-02 ~ 2026-03-18），当前数据已更新至 2026-03-19，且起始日期更早（2019-01-02）。
- **重跑 keep 的思路**：对所有标记为 `keep` 的实验，应优先用新数据重跑，获取最新指标，再决定是否继续在其基础上迭代。
- **避免重复**：`discard` 的思路不必重跑，除非有明确的改进方向。

---



### 策略持仓数据

数据来自 `回测报告_2026-03-20.xlsx` 的 **持仓详情** sheet，共 **1747 个交易日**（2019-01-02 ~ 2026-03-19）。

每行代表一个交易日，关键字段：

| 字段 | 说明 |
|------|------|
| `date` | 交易日期 |
| `holdings` | 当天持仓标的列表（字符串） |
| `count` | 持仓数量 |
| `turnover` | 换手率 |
| `daily_return` | **本周期持仓涨跌幅**（策略当天收益，这是核心信号） |
| `cum_value` | 累计净值 |

加载数据（内置缓存，同一进程内多次调用不重复读文件）：

```python
from backtest import load_data
df = load_data()  # 返回按日期升序排列的 DataFrame，共 1747 行
```

### 指数数据

`index_data/` 目录下包含 20 余个 A 股指数的日线数据，时间范围 2010-01-04 ~ 2026-03-19。

可用指数代码（部分）：

| 代码 | 名称 |
|------|------|
| `sh.000001` | 上证指数 |
| `sh.000300` | 沪深300 |
| `sh.000852` | 中证1000 |
| `sh.000905` | 中证500 |
| `sz.399006` | 创业板指 |
| `sz.399012` | 国证2000 |

加载指数数据（内置缓存）：

```python
from backtest import load_index_data

# 加载单个指数
idx = load_index_data('sh.000300')  # 列：date, code, open, high, low, close, volume, amount, turn, pctChg, index_name

# 加载所有指数
all_idx = load_index_data()
```

**重要：使用指数数据时，必须取与策略数据的交集日期**，避免日期不对齐：

```python
df = load_data()
idx = load_index_data('sh.000300')
common_dates = set(df['date']).intersection(set(idx['date']))
idx = idx[idx['date'].isin(common_dates)].reset_index(drop=True)
df_aligned = df[df['date'].isin(common_dates)].reset_index(drop=True)
# 此时 len(idx) == len(df_aligned)，日期一一对应
```

---

## 回测接口

回测框架在 `backtest.py`，**不得修改此文件**。

### `backtest(hold_flags, cost=0.001, verbose=True) -> dict`

核心函数。传入每天是否持有的信号列表，返回绩效指标。

```python
from backtest import backtest, load_data

df = load_data()
n = len(df)  # 1502

# hold_flags: 长度必须等于 n，True/1=持有，False/0=空仓
hold_flags = [True] * n  # 示例：全程持有
result = backtest(hold_flags, verbose=False)
```

**交易逻辑**：
- 空仓→持仓：当天收盘买入，当天收益 = `-cost`（不计当天涨跌）
- 持仓→空仓：当天收盘卖出，当天收益 = `daily_return - cost`
- 持续持仓：当天收益 = `daily_return`
- 持续空仓：当天收益 = `0`

**返回值**（dict）：

| 键 | 含义 |
|----|------|
| `annual_return` | 年化收益率（float） |
| `sharpe` | Sharpe 比率 |
| `max_drawdown` | 最大回撤（负数） |
| `calmar` | Calmar 比率 |
| `volatility` | 年化波动率 |
| `win_rate` | 胜率（持仓盈利天数 / 持仓总天数） |
| `total_return` | 总收益率 |
| `returns` | `pd.Series`，每日收益率，index 为日期 |

### `baseline(verbose=True) -> dict`

Baseline：全程持有，不扣交易成本。返回格式与 `backtest` 相同。

**Baseline 参考指标**（全程持有，2019-01-02 ~ 2026-03-19）：
- 年化收益：54.36%
- Sharpe：1.6993
- 最大回撤：-35.93%

### `compare(hold_flags) -> dict`

打印自定义策略与 baseline 的对比表，返回 `{'baseline': ..., 'strategy': ...}`。

---

## 目标

**核心目标：在不显著增加最大回撤的前提下，提升 Sharpe 比率。**

次要目标（按优先级）：
1. Sharpe > baseline（1.6993）
2. 最大回撤不超过 baseline 的 1.5 倍（-53.90%）
3. 年化收益不低于 baseline 的 60%（32.62%）

**简洁性原则**：同等效果下，信号越简单越好。一个复杂的信号带来微小提升不值得保留；一个简单信号带来同等效果则优先保留。

---

## 择时信号思路方向

以下是可以探索的方向，不限于此：

**基于策略自身数据**：
- `daily_return` 的时序特征：动量、均值回归、连续亏损回避、单日大跌过滤
- `turnover` 的过滤：换手率异常时回避
- `cum_value` 的趋势判断：净值曲线的移动平均、斜率
- 日历效应：月份季节性（历史上某些月份系统性亏损）、月初/月末

**结合指数数据**（使用 `load_index_data()`，注意取交集日期）：
- 大盘趋势过滤：沪深300/中证1000 均线方向，大盘下跌趋势时微盘股回避
- 指数动量：大盘近期涨跌幅作为微盘股风险信号
- 指数波动率：大盘波动率高时微盘股风险溢价上升
- 指数成交量：市场缩量时流动性风险上升
- 微盘股相对强弱：策略收益 vs 中证1000/国证2000 的相对表现
- 多指数组合信号：同时参考多个指数的状态

**联网寻找思路**（使用 WebSearch 工具）：
- 搜索"微盘股择时策略"、"小盘股风险因子"、"A股流动性危机预警"等关键词
- 参考学术论文或量化社区（如聚宽、优矿）的公开研究
- 关注微盘股特有风险：流动性危机、退市风险、监管政策冲击

**组合与机器学习**：
- 多个弱信号叠加（AND/OR 逻辑）
- 用历史特征预测次日是否持有（注意严格避免未来数据泄露）

---

## 实验循环

**一旦开始，不要停下来询问是否继续。持续运行50个实验，直到被人工中断，或者api调用次数达到上限**

**第一步：重跑历史 keep 思路**。在探索新信号之前，先把 `results/mar19/results.tsv` 中所有标记为 `keep` 的实验用新数据重跑一遍，记录最新指标。这些思路已被验证有效，重跑的目的是：
- 确认在新数据区间（2019-01-02 ~ 2026-03-19）上是否仍然有效
- 获取最新的 Sharpe/回撤数据，作为后续迭代的起点
- 注意：重跑时可以利用当天数据（见注意事项），信号逻辑可能需要相应调整

每轮实验流程：

1. **构思信号**：查看 `results.tsv` 避免重复，提出一个新的择时思路。
2. **编写信号脚本**：在 `results/<tag>/` 下创建 `exp_<idea>.py`，生成 `hold_flags`，调用 `backtest`。
3. **运行实验**：执行脚本，记录结果。
4. **记录到 TSV**：无论成功失败，都写入 `results/<tag>/results.tsv`。
5. **决策**：
   - Sharpe 提升且回撤可接受 → **keep**，在 TSV 标记，继续在此基础上迭代
   - 无改善 → **discard**，回到上一个 keep 的信号继续探索
   - 脚本报错 → **crash**，简单 bug 修复后重试，根本性问题直接跳过

**崩溃处理**：若脚本报错，先判断是笔误还是逻辑问题。笔误修复重跑；逻辑问题记录 crash 后换思路。

---

## 实验脚本模板

每个实验脚本放在 `results/<tag>/exp_<idea>.py`，结构如下：

```python
"""
实验：<简短描述>
思路：<为什么这个信号可能有效>
"""
import sys
sys.path.insert(0, '.')  # 脚本从项目根目录运行：conda run -n quant python results/<tag>/exp_xxx.py

import numpy as np
import pandas as pd
from backtest import load_data, backtest

df = load_data()
n = len(df)

# ── 在这里构建 hold_flags ──────────────────────────────────────
# 示例：基于过去 5 日收益动量
returns = df['daily_return'].values
hold_flags = []
for i in range(n):
    if i < 5:
        hold_flags.append(True)  # 前几天默认持有
    else:
        momentum = returns[i-5:i].mean()
        hold_flags.append(momentum > 0)
# ──────────────────────────────────────────────────────────────

result = backtest(hold_flags, verbose=False)

print(f"年化收益:  {result['annual_return']:.2%}")
print(f"Sharpe:    {result['sharpe']:.4f}")
print(f"最大回撤:  {result['max_drawdown']:.2%}")
print(f"胜率:      {result['win_rate']:.2%}")
print(f"持仓天数:  {sum(hold_flags)} / {n}")
```

---

## 结果记录格式

`results/<tag>/results.tsv`（制表符分隔，**不要用逗号**）：

```
idea	sharpe	annual_return	max_drawdown	hold_days	status	description
baseline	1.7441	56.90%	-35.92%	1502	keep	全程持有，无交易成本
momentum_5d	1.2345	45.00%	-30.00%	800	discard	5日动量，效果不如baseline
turnover_filter	1.8900	52.00%	-28.00%	1100	keep	换手率低于中位数时持有
```

字段说明：

| 字段 | 说明 |
|------|------|
| `idea` | 实验标识（与脚本名对应） |
| `sharpe` | Sharpe 比率，保留 4 位小数 |
| `annual_return` | 年化收益率，百分比格式 |
| `max_drawdown` | 最大回撤，百分比格式（负数） |
| `hold_days` | 持仓天数（`sum(hold_flags)`） |
| `status` | `keep` / `discard` / `crash` |
| `description` | 简短描述，说明思路和结论 |

崩溃时 sharpe/annual_return/max_drawdown 填 `0`，hold_days 填 `0`。

---

## 注意事项

- **关于当天数据的使用**：构建第 `i` 天的信号时，**可以使用 `df.iloc[i]` 的数据**（即当天的 `daily_return`、`turnover` 等）。原因：策略在临近收盘时决策，可以近似获取当天数据。但**不能使用 `df.iloc[i+1]` 及之后的数据**。
- **指数数据对齐**：使用 `load_index_data()` 时，必须取与策略数据的交集日期，再按日期 merge 或对齐，不能直接用行号索引。
- **`backtest.py` 只读**：不得修改回测逻辑，所有创意都在信号生成层面实现。
- **数据文件只读**：不得修改 Excel 文件和 index_data 目录下的文件。
- **结果目录结构**：
  ```
  results/
  └── <tag>/
      ├── results.tsv          # 实验记录
      ├── exp_single_large_loss_new.py
      └── ...
  ```
