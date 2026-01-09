import sys
import os
import time
import pandas as pd
import taos
import akshare as ak
from datetime import datetime

# === 路径注入 ===
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from config import DB_CONFIG
from futures.contract_utils import get_cffex_contracts

# 抓取配置
TARGET_UNDERLYINGS = ["IF", "IC", "IH", "IM"]
FREQ = "1"  # 1分钟线


def fetch_minute_data(symbol, period="1"):
    """
    抓取分钟线 (Akshare)
    """
    print(f"    ⬇️ 下载 {symbol} ({period}min) ...")
    try:
        # Akshare 接口: futures_zh_minute_sina
        df = ak.futures_zh_minute_sina(symbol=symbol, period=period)

        if df is None or df.empty:
            return pd.DataFrame()

        # 列名清洗
        # 返回列通常是: datetime, open, high, low, close, volume, hold
        rename_map = {
            "datetime": "ts",
            "volume": "vol",
            "hold": "oi"
        }
        df = df.rename(columns=rename_map)

        # 确保包含 needed columns
        required = ['ts', 'open', 'high', 'low', 'close', 'vol', 'oi']
        for c in required:
            if c not in df.columns:
                df[c] = 0

        df = df[required]

        # 类型转换
        df['ts'] = pd.to_datetime(df['ts'])
        cols = ['open', 'high', 'low', 'close', 'vol', 'oi']
        df[cols] = df[cols].apply(pd.to_numeric, errors='coerce').fillna(0)

        return df
    except Exception as e:
        print(f"    ⚠️ 下载失败: {e}")
        return pd.DataFrame()


def insert_batch_to_tdengine(conn, df, tags):
    """
    高性能批量写入分钟线
    """
    if df.empty:
        return

    cursor = conn.cursor()

    code = tags['code']
    product = tags['product']
    freq = tags['freq']

    # 子表名: f_min_IF2406 (加 min 前缀区别于日线)
    table_name = f"f_min_{code}"

    # 构造 SQL 头部 (自动建表)
    # 格式: INSERT INTO 子表 USING 超级表 TAGS (...) VALUES (row1), (row2)...
    head_sql = f"INSERT INTO {table_name} USING futures_min TAGS ('{code}', '{product}', '{freq}m') VALUES "

    # 构造 VALUES 列表
    values = []
    for _, row in df.iterrows():
        ts_str = row['ts'].strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        val_str = f"('{ts_str}', {row['open']}, {row['high']}, {row['low']}, {row['close']}, {row['vol']}, {row['oi']})"
        values.append(val_str)

    # 分批写入 (防止 SQL 过长报错，每 500 条写一次)
    batch_size = 500
    total_len = len(values)

    print(f"    💾 正在写入 {total_len} 条记录...")

    try:
        for i in range(0, total_len, batch_size):
            batch = values[i: i + batch_size]
            full_sql = head_sql + " ".join(batch)
            cursor.execute(full_sql)
        print(f"      ✅ 写入完成")
    except Exception as e:
        print(f"      ❌ SQL 写入错误: {e}")


def main():
    print(f"=== 开始执行期货【{FREQ}分钟线】更新 ===")

    # 1. 连接DB
    try:
        conn = taos.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database']
        )
        print("✅ 数据库连接成功")
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return

    # 2. 遍历抓取
    for underlying in TARGET_UNDERLYINGS:
        # 获取当月和下月合约 (分钟线通常只看近月，远月没什么成交量)
        contracts = get_cffex_contracts(underlying)
        target_contracts = contracts[:2]  # 只取前两个

        print(f"\n>>> 处理品种: {underlying}, 合约: {target_contracts}")

        for code in target_contracts:
            # 抓取
            df = fetch_minute_data(code, period=FREQ)

            # 入库
            if not df.empty:
                tags = {
                    "code": code,
                    "product": underlying,
                    "freq": FREQ
                }
                insert_batch_to_tdengine(conn, df, tags)

            # 必须 sleep，新浪分钟线接口稍微频繁点就会封 IP
            time.sleep(1.5)

    conn.close()
    print("\n=== 分钟线任务完成 ===")


if __name__ == "__main__":
    main()