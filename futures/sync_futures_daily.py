import sys
import os
import time
import pandas as pd
import taos
from datetime import datetime

# === 路径注入，引用根目录配置 ===
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from config import DB_CONFIG
from futures.contract_utils import get_cffex_contracts
from futures.data_fetcher import fetch_and_clean

# 需要抓取的品种
TARGET_UNDERLYINGS = ["IF", "IC", "IH", "IM"]


def insert_to_tdengine(conn, df, tags):
    """
    将 DataFrame 写入 TDengine 超级表 futures_daily
    """
    if df.empty:
        return

    cursor = conn.cursor()

    # 1. 提取 Tags
    code = tags['code']  # 如 IF2406
    product = tags['underlying']  # 如 IF

    # 子表名 (TDengine要求子表名唯一，通常用 product_code 格式，这里直接用 code 也行但建议加前缀防止数字开头)
    # 比如: f_IF2406
    table_name = f"f_{code}"

    print(f"    ↳ 正在写入 {len(df)} 条数据到子表: {table_name} ...")

    # 2. 拼接 SQL
    # 注意：使用自动建表语法 (INSERT INTO ... USING ... TAGS ...)
    # 数据库字段: ts, open, high, low, close, vol, amount, oi, settle
    # DataFrame字段: ts, open, high, low, close, vol, open_interest (C的代码里叫这个)

    # 修正字段映射
    if 'open_interest' in df.columns:
        df = df.rename(columns={'open_interest': 'oi'})

    # 补全缺失字段 (amount 和 settle 如果没有就填 0)
    if 'amount' not in df.columns: df['amount'] = 0
    if 'settle' not in df.columns: df['settle'] = 0

    # 3. 批量写入 (为了性能，每 100 条拼一个大 SQL，或者直接拼一个巨大的)
    # 这里演示最稳妥的逐行拼接成一个大 Batch

    # 头部
    head_sql = f"INSERT INTO {table_name} USING futures_daily TAGS ('{code}', '{product}') VALUES "

    values_list = []
    for _, row in df.iterrows():
        # 时间处理: 确保是字符串格式
        ts_str = row['ts'].strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

        # 处理 NaN
        o = row['open'] if pd.notnull(row['open']) else 0
        h = row['high'] if pd.notnull(row['high']) else 0
        l = row['low'] if pd.notnull(row['low']) else 0
        c = row['close'] if pd.notnull(row['close']) else 0
        v = row['vol'] if pd.notnull(row['vol']) else 0
        amt = row['amount'] if pd.notnull(row['amount']) else 0
        oi = row['oi'] if pd.notnull(row['oi']) else 0
        s = row['settle'] if pd.notnull(row['settle']) else 0

        # 拼装值
        val_str = f"('{ts_str}', {o}, {h}, {l}, {c}, {v}, {amt}, {oi}, {s})"
        values_list.append(val_str)

    # 4. 执行 SQL
    if values_list:
        try:
            # TDengine 一次 SQL 长度有限制，如果数据量大(>1000行)建议分批
            # 期货日线通常数据量小，一次性插入没问题
            full_sql = head_sql + " ".join(values_list)
            cursor.execute(full_sql)
            print(f"      ✅ 写入成功")
        except Exception as e:
            print(f"      ❌ SQL执行失败: {e}")


def main():
    print("=== 开始执行期货日线更新 (Production Mode) ===")

    # 1. 连接数据库
    try:
        conn = taos.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database']
        )
        print("✅ 数据库连接成功")
    except Exception as e:
        print(f"❌ 无法连接数据库，任务终止: {e}")
        return

    # 2. 循环品种
    for underlying in TARGET_UNDERLYINGS:
        print(f"\n>>> 处理品种: {underlying}")

        # 获取合约列表 (依赖 contract_utils.py)
        try:
            contracts = get_cffex_contracts(underlying)
        except Exception as e:
            print(f"    ⚠️ 获取合约列表失败: {e}")
            continue

        print(f"    找到合约: {contracts}")

        # 遍历具体合约
        for code in contracts:
            # 下载数据 (依赖 data_fetcher.py)
            df = fetch_and_clean(code)

            if not df.empty:
                tags = {"code": code, "underlying": underlying}
                insert_to_tdengine(conn, df, tags)
            else:
                print(f"    ⚠️ {code} 无数据")

            time.sleep(0.5)  # 稍微歇一下，防封IP

    conn.close()
    print("\n=== 全部任务完成 ===")


if __name__ == "__main__":
    main()