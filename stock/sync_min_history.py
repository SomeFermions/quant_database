import sys
import os
import time
import pandas as pd
import akshare as ak
import taos
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

# 注入路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from config import DB_CONFIG

# === 配置区域 ===
FREQ = "1"
MAX_WORKERS = 3  # ⚠️ 跑历史数据极易封IP，并发必须调低！不要超过 4
START_DATE = "2024-01-01 09:30:00"  # 你想回溯的起始时间


def get_market_code(symbol):
    if symbol.startswith(('60', '68')): return 'SH'
    if symbol.startswith(('00', '30')): return 'SZ'
    if symbol.startswith(('4', '8')): return 'BJ'
    return 'CN'


def fetch_and_insert_history(code):
    conn = None
    try:
        # === 核心区别：指定更早的 start_date ===
        df = ak.stock_zh_a_hist_min_em(
            symbol=code,
            start_date=START_DATE,
            period=FREQ,
            adjust="qfq"
        )

        if df is None or df.empty:
            return "empty"

        # 2. 清洗
        rename_map = {
            "时间": "ts",
            "开盘": "open", "最高": "high", "最低": "low", "收盘": "close",
            "成交量": "vol", "成交额": "amount"
        }
        df = df.rename(columns=rename_map)

        # 类型转换
        df['ts'] = pd.to_datetime(df['ts'])
        num_cols = ['open', 'high', 'low', 'close', 'vol', 'amount']
        # 确保列存在
        for c in num_cols:
            if c not in df.columns: df[c] = 0
        df[num_cols] = df[num_cols].apply(pd.to_numeric, errors='coerce')

        # 3. 入库
        conn = taos.connect(**DB_CONFIG)
        cursor = conn.cursor()

        market = get_market_code(code)
        table_name = f"stock_min_{code}"

        # === 核心区别：不再 tail(240)，而是全量写入 ===
        # 拼装批量 SQL
        head_sql = f"INSERT INTO {table_name} USING stock_min TAGS ('{code}', '{market}', '{FREQ}m') VALUES "

        vals = []
        for _, row in df.iterrows():
            ts_str = row['ts'].strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            v = f"('{ts_str}', {row['open']}, {row['high']}, {row['low']}, {row['close']}, {row['vol']}, {row['amount']}, 0)"
            vals.append(v)

        # 分批写入 (历史数据可能几千条，一次 SQL 可能会超长)
        batch_size = 500
        for i in range(0, len(vals), batch_size):
            batch_vals = vals[i: i + batch_size]
            if batch_vals:
                full_sql = head_sql + " ".join(batch_vals)
                cursor.execute(full_sql)

        return f"success_{len(vals)}"  # 返回写入条数

    except Exception as e:
        return "fail"
    finally:
        if conn: conn.close()


def run_history_backfill():
    print(f"🚀 开始执行股票【历史分钟线】回溯补全 (Workers={MAX_WORKERS})...")
    print(f"⚠️ 注意：接口可能只能返回最近几个月的数据，这是源端限制。")

    # 1. 获取列表
    stock_info = ak.stock_info_a_code_name()
    all_codes = stock_info['code'].astype(str).tolist()
    print(f"    📋 任务总数: {len(all_codes)} 只股票")

    # 2. 线程池
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_map = {executor.submit(fetch_and_insert_history, code): code for code in all_codes}

        done = 0
        for future in as_completed(future_map):
            code = future_map[future]
            res = future.result()

            done += 1
            if done % 20 == 0:
                print(f"    进度: {done}/{len(all_codes)} | 最新: {code} -> {res}")

    print("\n✅ 历史数据回溯完成！")


if __name__ == "__main__":
    run_history_backfill()