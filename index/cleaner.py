import pandas as pd

def clean_index_df(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    清洗 Akshare 股指日线数据
    """
    if df_raw is None or df_raw.empty:
        return pd.DataFrame()

    df = df_raw.copy()

    # 1. 统一列名 (强制对齐 quant_db 标准)
    # Akshare 股指接口返回: date, open, high, low, close, volume
    col_map = {
        "date": "ts", "日期": "ts",
        "open": "open", "开盘": "open",
        "high": "high", "最高": "high",
        "low": "low", "最低": "low",
        "close": "close", "收盘": "close",
        "volume": "vol", "成交量": "vol",
        "amount": "amount", "成交额": "amount"
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    # 2. 补全缺失列
    required = ["ts", "open", "high", "low", "close", "vol", "amount"]
    for c in required:
        if c not in df.columns:
            df[c] = 0.0

    # 3. 类型转换
    df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
    cols_to_numeric = ["open", "high", "low", "close", "vol", "amount"]
    df[cols_to_numeric] = df[cols_to_numeric].apply(pd.to_numeric, errors="coerce")

    # 4. 去除无效行
    df = df.dropna(subset=["ts", "close"])
    df = df.sort_values("ts").reset_index(drop=True)

    return df[required]

