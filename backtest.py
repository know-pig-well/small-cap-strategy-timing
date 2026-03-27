"""
回测框架
- baseline: 每天均持有策略
- 支持传入每天是否持有策略的 list，返回年化收益、Sharpe、最大回撤等指标
"""

from typing import Optional
import pandas as pd
import numpy as np
import quantstats as qs
import warnings
warnings.filterwarnings('ignore')

EXCEL_PATH = '满仓策略回测报告\回测报告_2026-03-24-10只-1.xlsx'
SHEET_NAME = '持仓详情'
INDEX_DATA_PATH = 'index_data/all_indices_daily.csv'

# 交易成本（单边，买入或卖出各收一次）
TRANSACTION_COST = 0.001  # 0.1%

# 模块级缓存
_cache_strategy_df: Optional[pd.DataFrame] = None
_cache_index_df: Optional[pd.DataFrame] = None


def load_data(excel_path: str = EXCEL_PATH, sheet_name: str = SHEET_NAME) -> pd.DataFrame:
    """加载持仓详情数据，返回按日期升序排列的 DataFrame（带模块级缓存）"""
    # global _cache_strategy_df
    # if _cache_strategy_df is not None:
    #     return _cache_strategy_df
    df = pd.read_excel(excel_path, sheet_name=sheet_name)
    df.columns = ['date', 'holdings', 'count', 'turnover', 'daily_return', 'cum_value']
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').reset_index(drop=True)
    # _cache_strategy_df = df
    return df


def load_index_data(index_code: Optional[str] = None) -> pd.DataFrame:
    """
    加载指数日线数据（带模块级缓存）。

    Parameters
    ----------
    index_code : str or None
        指定指数代码（如 'sh.000300'），None 则返回所有指数。
        可用代码见 index_data/数据摘要.csv。

    Returns
    -------
    pd.DataFrame
        列：date, code, open, high, low, close, volume, amount, turn, pctChg, index_name
        已按 date 升序排列，date 为 datetime 类型。
        若指定 index_code，只返回该指数的行。

    Notes
    -----
    回测时应只使用与策略数据的交集日期，示例：
        df = load_data()
        idx = load_index_data('sh.000300')
        common_dates = set(df['date']).intersection(idx['date'])
        idx = idx[idx['date'].isin(common_dates)].reset_index(drop=True)
    """
    global _cache_index_df
    if _cache_index_df is None:
        raw = pd.read_csv(INDEX_DATA_PATH)
        raw.columns = [c.strip() for c in raw.columns]
        raw['date'] = pd.to_datetime(raw['date'])
        raw = raw.sort_values(['date', 'code']).reset_index(drop=True)
        _cache_index_df = raw
    if index_code is not None:
        return _cache_index_df[_cache_index_df['code'] == index_code].reset_index(drop=True)
    return _cache_index_df


def backtest(hold_flags: list, cost: float = TRANSACTION_COST, verbose: bool = True, df=None) -> dict:
    """
    回测函数

    Parameters
    ----------
    hold_flags : list of bool/int
        长度必须等于数据总天数。
        True/1 表示当天持有策略，False/0 表示当天空仓。
    cost : float
        单边交易成本比例，默认 0.1%。
    verbose : bool
        是否打印 quantstats 报告摘要。

    Returns
    -------
    dict
        包含以下指标：
        - annual_return   年化收益率
        - sharpe          Sharpe 比率
        - max_drawdown    最大回撤（负数）
        - calmar          Calmar 比率
        - volatility      年化波动率
        - win_rate        胜率（盈利天数 / 持仓天数）
        - total_return    总收益率
        - returns         pd.Series，每日收益率（含交易成本）
    """
    if df is None:
        df = load_data()
    n = len(df)

    if len(hold_flags) != n:
        raise ValueError(f"hold_flags 长度 ({len(hold_flags)}) 必须等于数据天数 ({n})")

    flags = [bool(f) for f in hold_flags]

    # 计算每日策略收益（含交易成本）
    daily_rets = []
    in_position = False  # 当前是否持仓

    for flag, row in zip(flags, df.itertuples()):
        strategy_ret = row.daily_return  # 当天策略本身的涨跌幅

        if flag and not in_position:
            # 空仓 -> 持仓：当天收盘买入，当天收益为0，扣除买入成本
            net_ret = -cost
            in_position = True
        elif not flag and in_position:
            # 持仓 -> 空仓：当天收盘卖出，当天仍享受策略收益，再扣卖出成本
            net_ret = strategy_ret - cost
            in_position = False
        elif flag and in_position:
            # 持续持仓
            net_ret = strategy_ret
        else:
            # 持续空仓
            net_ret = 0.0

        daily_rets.append(net_ret)

    returns = pd.Series(daily_rets, index=df['date'], name='strategy')

    # 用 quantstats 计算指标
    annual_return = qs.stats.cagr(returns)
    sharpe = qs.stats.sharpe(returns)
    max_dd = qs.stats.max_drawdown(returns)
    calmar = qs.stats.calmar(returns)
    volatility = qs.stats.volatility(returns)
    total_return = qs.stats.comp(returns)

    # 胜率：持仓且盈利的天数 / 持仓总天数
    held_rets = returns[returns != 0]
    win_rate = (held_rets > 0).sum() / len(held_rets) if len(held_rets) > 0 else 0.0

    result = {
        'annual_return': annual_return,
        'sharpe': sharpe,
        'max_drawdown': max_dd,
        'calmar': calmar,
        'volatility': volatility,
        'win_rate': win_rate,
        'total_return': total_return,
        'returns': returns,
    }

    if verbose:
        _print_metrics(result, label='自定义策略')

    return result


def baseline(verbose: bool = True, df=None) -> dict:
    """
    Baseline：每天均持有策略
    等价于 backtest([True] * n)，但不扣交易成本（始终持仓）
    """
    if df is None:
        df = load_data()
    returns = pd.Series(df['daily_return'].values, index=df['date'], name='baseline')

    annual_return = qs.stats.cagr(returns)
    sharpe = qs.stats.sharpe(returns)
    max_dd = qs.stats.max_drawdown(returns)
    calmar = qs.stats.calmar(returns)
    volatility = qs.stats.volatility(returns)
    total_return = qs.stats.comp(returns)
    held_rets = returns[returns != 0]
    win_rate = (held_rets > 0).sum() / len(held_rets) if len(held_rets) > 0 else 0.0

    result = {
        'annual_return': annual_return,
        'sharpe': sharpe,
        'max_drawdown': max_dd,
        'calmar': calmar,
        'volatility': volatility,
        'win_rate': win_rate,
        'total_return': total_return,
        'returns': returns,
    }

    if verbose:
        _print_metrics(result, label='Baseline（全程持有）')

    return result


def compare(hold_flags: list, cost: float = TRANSACTION_COST):
    """对比自定义策略与 baseline"""
    print('=' * 55)
    b = baseline(verbose=False)
    s = backtest(hold_flags, cost=cost, verbose=False)

    metrics = [
        ('年化收益', 'annual_return', '{:.2%}'),
        ('总收益',   'total_return',  '{:.2%}'),
        ('Sharpe',  'sharpe',        '{:.4f}'),
        ('最大回撤', 'max_drawdown',  '{:.2%}'),
        ('Calmar',  'calmar',        '{:.4f}'),
        ('年化波动', 'volatility',    '{:.2%}'),
        ('胜率',    'win_rate',      '{:.2%}'),
    ]

    print(f"{'指标':<12} {'Baseline':>14} {'自定义策略':>14}")
    print('-' * 45)
    for label, key, fmt in metrics:
        bv = fmt.format(b[key])
        sv = fmt.format(s[key])
        print(f"{label:<12} {bv:>14} {sv:>14}")
    print('=' * 55)

    return {'baseline': b, 'strategy': s}


def _print_metrics(result: dict, label: str = '策略'):
    print(f'\n===== {label} =====')
    print(f"  年化收益:  {result['annual_return']:.2%}")
    print(f"  总收益:    {result['total_return']:.2%}")
    print(f"  Sharpe:    {result['sharpe']:.4f}")
    print(f"  最大回撤:  {result['max_drawdown']:.2%}")
    print(f"  Calmar:    {result['calmar']:.4f}")
    print(f"  年化波动:  {result['volatility']:.2%}")
    print(f"  胜率:      {result['win_rate']:.2%}")


# ── 示例用法 ──────────────────────────────────────────────────
if __name__ == '__main__':
    df = load_data()
    n = len(df)
    print(f'数据共 {n} 个交易日，时间范围：{df["date"].iloc[0].date()} ~ {df["date"].iloc[-1].date()}')

    # 1. Baseline
    baseline()

    # 2. 示例：只持有奇数行（每隔一天持有）
    flags_alt = [i % 2 == 0 for i in range(n)]
    compare(flags_alt)
