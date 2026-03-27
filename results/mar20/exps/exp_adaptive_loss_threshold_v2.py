"""
实验：adaptive_loss_threshold_v2
思路：根据近期波动率动态调整亏损阈值
高波动期（近20日波动率>历史中位数）：阈值-1.5%
低波动期：阈值-2.5%
"""
import sys
sys.path.insert(0, '.')

import numpy as np
from backtest import load_data, backtest

df = load_data()
n = len(df)
returns = df['daily_return'].values

vol20 = np.array([np.std(returns[max(0,i-20):i]) if i >= 20 else 0 for i in range(n)])

hold_flags = []
for i in range(n):
    if i < 40:
        hold_flags.append(True)
        continue
    hist_vol = vol20[20:i]
    median_vol = np.median(hist_vol)
    thresh = -0.015 if vol20[i] > median_vol else -0.025
    hold_flags.append(returns[i-1] >= thresh)

result = backtest(hold_flags, verbose=False)
print(f"年化收益:  {result['annual_return']:.2%}")
print(f"Sharpe:    {result['sharpe']:.4f}")
print(f"最大回撤:  {result['max_drawdown']:.2%}")
print(f"胜率:      {result['win_rate']:.2%}")
print(f"持仓天数:  {sum(hold_flags)} / {n}")
