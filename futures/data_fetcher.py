# data_fetcher.py
import akshare as ak
import pandas as pd
import time

def fetch_and_clean(symbol_code):
    """
    下载并清洗单只期货的数据
    :param symbol_code: 如 'IF2401'
    :return: 清洗好的 DataFrame
    """
    print(f"正在下载: {symbol_code} ...")
    
    try:
        # 1. 调用 Akshare 接口 (使用新浪源，速度较快)
        df = ak.futures_zh_daily_sina(symbol=symbol_code)
        
        # 模拟数据源为空的情况（比如合约还没上市）
        if df is None or df.empty:
            print(f"⚠️ {symbol_code} 无数据")
            return pd.DataFrame()

        # 2. 列名映射 (根据数据库 Schema 修改)
        # Akshare返回通常是: 日期, 开盘, 最高, 最低, 收盘, 成交量, 持仓量, 动态结算价
        rename_map = {
            "日期": "ts",
            "date": "ts", # 防御性编程，防止 akshare 变卦
            "开盘": "open", "最高": "high", "最低": "low", "收盘": "close",
            "成交量": "vol", "持仓量": "open_interest", "hold": "open_interest"
        }
        df = df.rename(columns=rename_map)
        
        # 3. 筛选需要的列
        required_cols = ['ts', 'open', 'high', 'low', 'close', 'vol', 'open_interest']
        # 确保这些列都在，不在的补 NaN
        for col in required_cols:
            if col not in df.columns:
                df[col] = None
        
        df = df[required_cols]

        # 4. 数据清洗 (关键！)
        # 时间格式统一
        df['ts'] = pd.to_datetime(df['ts'])
        
        # 价格不能为 0 或 NaN -> 使用 ffill (前向填充)
        price_cols = ['open', 'high', 'low', 'close']
        df[price_cols] = df[price_cols].ffill()
        
        # 如果还有 NaN (说明上市第一天就缺数据)，删掉
        df = df.dropna(subset=price_cols)
        
        # 量可以填 0
        df['vol'] = df['vol'].fillna(0)
        df['open_interest'] = df['open_interest'].fillna(0)

        return df

    except Exception as e:
        print(f"❌ 下载 {symbol_code} 失败: {e}")
        return pd.DataFrame()