"""
实验：万得微盘指数大跌信号
思路：万得微盘指数更直接反映微盘股整体走势，当该指数大跌时可能预示微盘股风险上升
在当前最优策略基础上叠加：万得微盘指数前日跌>2.5%次日空仓
"""
import sys
sys.path.insert(0, '.')

import numpy as np
import pandas as pd
from backtest import load_data, backtest

# 加载策略数据
df = load_data()
n = len(df)

# 加载万得微盘指数
wind_micro = pd.read_csv('index_data/wind_micro.csv')
wind_micro['date'] = pd.to_datetime(wind_micro['date'])

# 对齐日期
common_dates = set(df['date']).intersection(set(wind_micro['date']))
df_aligned = df[df['date'].isin(common_dates)].reset_index(drop=True)
wind_aligned = wind_micro[wind_micro['date'].isin(common_dates)].reset_index(drop=True)

# 确保日期对齐
df_aligned = df_aligned.sort_values('date').reset_index(drop=True)
wind_aligned = wind_aligned.sort_values('date').reset_index(drop=True)

n = len(df_aligned)
returns = df_aligned['daily_return'].values
wind_pct = wind_aligned['pct_chg'].values

# 当前最优策略参数
BASE_LOSS_THRESH = -1.4
HIGH_RISK_LOSS_THRESH = -0.7
RISK_WINDOW = 40
RISK_COUNT_THRESH = 2
BAD_MONTHS = [1, 4, 12]
PARTIAL_THRESH = 0.3
GAIN_THRESH = 3.5

# 新增：万得微盘指数大跌阈值
WIND_DROP_THRESH = -2.5

hold_flags = []
skip_until_positive = False
risk_count = 0

for i in range(n):
    month = df_aligned.iloc[i]['date'].month

    # 更新高风险期计数
    if i >= RISK_WINDOW:
        window_returns = returns[i-RISK_WINDOW:i]
        risk_count = np.sum(window_returns < -2.0)

    # 确定当前阈值
    if risk_count > RISK_COUNT_THRESH:
        loss_thresh = HIGH_RISK_LOSS_THRESH
    else:
        loss_thresh = BASE_LOSS_THRESH

    # 检查是否需要空仓直到正收益日
    if i > 0:
        prev_ret = returns[i-1]
        if prev_ret < loss_thresh / 100:
            skip_until_positive = True
        if skip_until_positive and prev_ret > 0:
            skip_until_positive = False

    # 检查前日大涨信号
    skip_after_gain = False
    if i > 0 and returns[i-1] > GAIN_THRESH / 100:
        skip_after_gain = True

    # 新增：检查万得微盘指数前日大跌
    skip_wind_drop = False
    if i > 0 and wind_pct[i-1] < WIND_DROP_THRESH:
        skip_wind_drop = True

    # 坏月份partial逻辑
    if month in BAD_MONTHS:
        if i > 0 and returns[i-1] > PARTIAL_THRESH / 100:
            hold = True
        else:
            hold = False
    else:
        hold = True

    # 应用skip逻辑
    if skip_until_positive or skip_after_gain or skip_wind_drop:
        hold = False

    hold_flags.append(hold)

result = backtest(hold_flags, verbose=False)

print(f"年化收益:  {result['annual_return']:.2%}")
print(f"Sharpe:    {result['sharpe']:.4f}")
print(f"最大回撤:  {result['max_drawdown']:.2%}")
print(f"胜率:      {result['win_rate']:.2%}")
print(f"持仓天数:  {sum(hold_flags)} / {n}")
