import sys
import os
import time
import pandas as pd
import akshare as ak
import taos
from datetime import datetime

# 注入路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from config import DB_CONFIG
from index.cleaner import clean_index_df

# === 核心配置 ===
# 常用重要指数列表 (可根据总监要求随时添加)
# 000001: 上证指数, 000300: 沪深300, 000905: 中证500, 000852: 中证1000
# 399001: 深证成指, 399006: 创业板指, 000016: 上证50
TARGET_INDICES = {
    "sh000001": "上证指数",
    "sh000300": "沪深300",
    "sh000905": "中证500",
    "sh000016": "上证50",
    "sz399001": "深证成指",
    "sz399006": "创业板指"
}


def sync_one_index(conn, symbol, name):
    print(f"    ⬇️ 正在更新: {symbol} ({name})...")
    try:
        # Akshare 接口: stock_zh_index_daily (支持 sh000001 这种格式)
        # 默认下载全量，因为数据量很小(几千行)，每次全量覆盖或增量插入都行
        # 这里演示: 下载全量 -> 入库
        df_raw = ak.stock_zh_index_daily(symbol=symbol)

        df = clean_index_df(df_raw)
        if df.empty:
            print(f"      ⚠️ 数据为空")
            return

        # 这里的 symbol 比如 sh000001，拆分 market 和 code
        market = symbol[:2].upper()  # SH
        code = symbol[2:]  # 000001

        # 子表名: index_SH_000001
        table_name = f"index_{market}_{code}"

        cursor = conn.cursor()

        # 批量拼接 SQL (指数数据少，直接全拼)
        # INSERT INTO index_SH_000001 USING index_daily TAGS ('000001', 'SH') VALUES ...
        head_sql = f"INSERT INTO {table_name} USING index_daily TAGS ('{code}', '{market}') VALUES "

        vals = []
        # 优化：只取最近 5 天的数据进行“增量更新” (防止重复写入报错或太慢)
        # 如果是第一次跑，请把 .tail(5) 去掉，跑一次全量
        recent_df = df.tail(10)

        for _, row in recent_df.iterrows():
            ts_str = row['ts'].strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            v = f"('{ts_str}', {row['open']}, {row['high']}, {row['low']}, {row['close']}, {row['vol']}, {row['amount']})"
            vals.append(v)

        if vals:
            sql = head_sql + " ".join(vals)
            cursor.execute(sql)
            print(f"      ✅ 写入成功 ({len(vals)} 条)")

    except Exception as e:
        print(f"      ❌ 失败: {e}")


def run_index_update():
    print("🚀 开始执行股指日线更新...")
    try:
        conn = taos.connect(**DB_CONFIG)
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return

    for symbol, name in TARGET_INDICES.items():
        sync_one_index(conn, symbol, name)
        time.sleep(1)  # 礼貌爬虫

    conn.close()
    print("✅ 股指更新完成")


if __name__ == "__main__":
    run_index_update()