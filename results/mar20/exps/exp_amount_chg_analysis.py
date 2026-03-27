"""
实验：amount_chg_analysis
思路：分析成交额变化与次日收益的关系，找有效阈值
"""
import sys
sys.path.insert(0, '.')

import numpy as np
import pandas as pd
from backtest import load_data, load_index_data

df = load_data()
n = len(df)
returns = df['daily_return'].values

idx = load_index_data('sh.000001')
common = set(df['date']).intersection(set(idx['date']))
idx = idx[idx['date'].isin(common)].sort_values('date').reset_index(drop=True)
df_a = df[df['date'].isin(common)].sort_values('date').reset_index(drop=True)

idx['amount_chg'] = idx['amount'].pct_change()
idx['amount_ma20'] = idx['amount'].rolling(20).mean()
idx['amount_ratio'] = idx['amount'] / idx['amount_ma20']

# 对齐
date_chg = dict(zip(idx['date'], idx['amount_chg']))
date_ratio = dict(zip(idx['date'], idx['amount_ratio']))

chg_arr = np.array([date_chg.get(d, np.nan) for d in df['date']])
ratio_arr = np.array([date_ratio.get(d, np.nan) for d in df['date']])

print("=== 成交额日变化与次日收益 ===")
for thresh in [-0.4, -0.3, -0.2, -0.1, 0.1, 0.2, 0.3, 0.4]:
    if thresh < 0:
        mask = chg_arr[:-1] < thresh
        label = f"缩量>{abs(thresh):.0%}"
    else:
        mask = chg_arr[:-1] > thresh
        label = f"放量>{thresh:.0%}"
    mask = mask & ~np.isnan(chg_arr[:-1])
    next_rets = returns[1:][mask]
    if len(next_rets) > 5:
        print(f"  {label}: 次日均值={next_rets.mean():.4%}, 正收益率={(next_rets>0).mean():.2%}, 天数={mask.sum()}")

print("\n=== 成交额/MA20比值与次日收益 ===")
for lo, hi in [(0, 0.7), (0.7, 0.9), (0.9, 1.1), (1.1, 1.3), (1.3, 99)]:
    mask = (ratio_arr[:-1] >= lo) & (ratio_arr[:-1] < hi) & ~np.isnan(ratio_arr[:-1])
    next_rets = returns[1:][mask]
    if len(next_rets) > 5:
        print(f"  ratio [{lo:.1f},{hi:.1f}): 次日均值={next_rets.mean():.4%}, 正收益率={(next_rets>0).mean():.2%}, 天数={mask.sum()}")
