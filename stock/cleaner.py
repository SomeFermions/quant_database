# stock/cleaner.py
import pandas as pd
import numpy as np


def clean_stock_df(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    清洗 Akshare 股票日线数据
    """
    if df_raw.empty:
        return pd.DataFrame()

    # 1. 重命名 (中 -> 英)
    rename_map = {
        "日期": "ts",
        "开盘": "open", "最高": "high", "最低": "low", "收盘": "close",
        "成交量": "vol", "成交额": "amount",
        # 兼容 akshare 不同接口的列名
        "date": "ts", "volume": "vol"
    }
    df = df_raw.rename(columns={k: v for k, v in rename_map.items() if k in df_raw.columns})

    # 2. 筛选列
    required = ["ts", "open", "high", "low", "close", "vol", "amount"]
    # 如果缺列，补 0 (防止个别冷门股票字段不全)
    for col in required:
        if col not in df.columns:
            df[col] = 0.0

    df = df[required]

    # 3. 类型转换
    df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
    cols_to_numeric = ["open", "high", "low", "close", "vol", "amount"]
    df[cols_to_numeric] = df[cols_to_numeric].apply(pd.to_numeric, errors="coerce")

    # 4. 处理 NaN
    # 价格用前值填充 (ffill)，还不行就丢弃
    df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].ffill()
    df = df.dropna(subset=["ts", "close"])

    # 量填 0
    df[["vol", "amount"]] = df[["vol", "amount"]].fillna(0.0)

    # 5. 简单风控 (High < Low 的脏数据丢弃)
    mask = df['high'] >= df['low']
    df = df[mask]

    return df


