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

# === 配置 ===
FREQ = "1"  # 1分钟线
MAX_WORKERS = 4  # ⚠️ 东财接口由于包含历史数据，建议并发开小一点，设为 4 比较稳妥
BATCH_SIZE = 50  # 进度条步长


def get_market_code(symbol):
    """
    用于生成 Tag 的市场标识
    """
    if symbol.startswith(('60', '68')): return 'SH'
    if symbol.startswith(('00', '30')): return 'SZ'
    if symbol.startswith(('4', '8')): return 'BJ'
    return 'CN'


def fetch_and_insert_one(code):
    """
    单个股票的处理逻辑：下载(Eastmoney) -> 清洗 -> 拼SQL -> 写入
    """
    conn = None
    try:
        # === 核心修改点：切换到东方财富接口 ===
        # 接口: stock_zh_a_hist_min_em
        # 优势: 自动识别市场，不需要 sh/sz 前缀，支持 qfq
        df = ak.stock_zh_a_hist_min_em(
            symbol=code,
            start_date=datetime.now().strftime("%Y-%m-%d 09:30:00"),  # 限制只取今天，加快速度
            period=FREQ,
            adjust="qfq"
        )

        # 如果是晚上跑，且今天没有数据（比如周末），东财可能会返回最近一个交易日的数据
        # 或者返回空。
        if df is None or df.empty:
            return "empty"

        # 2. 清洗 (东财的列名是中文，需要映射)
        # 返回列: 时间, 开盘, 收盘, 最高, 最低, 成交量, 成交额, ...
        rename_map = {
            "时间": "ts",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "vol",
            "成交额": "amount"
        }
        df = df.rename(columns=rename_map)

        # 3. 数据类型转换
        df['ts'] = pd.to_datetime(df['ts'])

        # 确保只保留需要的列
        required_cols = ['ts', 'open', 'high', 'low', 'close', 'vol', 'amount']
        # 补全可能缺失的列
        for c in required_cols:
            if c not in df.columns:
                df[c] = 0

        num_cols = ['open', 'high', 'low', 'close', 'vol', 'amount']
        df[num_cols] = df[num_cols].apply(pd.to_numeric, errors='coerce')

        # 4. 入库 (建立独立连接)
        conn = taos.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database']
        )
        cursor = conn.cursor()

        market = get_market_code(code)
        table_name = f"stock_min_{code}"  # 子表名: stock_min_000001

        # 拼装批量 Insert SQL
        head_sql = f"INSERT INTO {table_name} USING stock_min TAGS ('{code}', '{market}', '{FREQ}m') VALUES "

        vals = []
        # 只取最近 240 条 (防止接口把过去几年的分钟线都下回来，那就太慢了)
        recent_df = df.tail(240)

        for _, row in recent_df.iterrows():
            ts_str = row['ts'].strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            # 顺序: ts, open, high, low, close, vol, amount, factor
            v = f"('{ts_str}', {row['open']}, {row['high']}, {row['low']}, {row['close']}, {row['vol']}, {row['amount']}, 0)"
            vals.append(v)

        if vals:
            full_sql = head_sql + " ".join(vals)
            cursor.execute(full_sql)
            return "success"
        else:
            return "empty"

    except KeyError:
        # 东财接口有时对停牌股票返回的列不全，导致 rename 失败
        return "fail_schema"
    except Exception as e:
        # print(f"DEBUG: {code} Error: {e}") # 调试用
        return "fail"
    finally:
        if conn: conn.close()


def run_stock_min_update():
    print(f"🚀 开始执行股票【{FREQ}分钟线】更新 (Interface: Eastmoney)...")
    t0 = time.time()

    # 1. 获取股票列表
    try:
        stock_info = ak.stock_info_a_code_name()
        all_codes = stock_info['code'].astype(str).tolist()
        print(f"    📋 共获取到 {len(all_codes)} 只股票")
    except Exception as e:
        print(f"    ❌ 无法获取股票列表: {e}")
        return

    # 2. 线程池并发
    stats = {"success": 0, "fail": 0, "empty": 0}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_map = {executor.submit(fetch_and_insert_one, code): code for code in all_codes}

        done_count = 0
        for future in as_completed(future_map):
            res = future.result()

            if res == "success":
                stats["success"] += 1
            elif res == "empty":
                stats["empty"] += 1
            else:
                stats["fail"] += 1

            done_count += 1
            if done_count % 50 == 0:
                print(
                    f"    进度: {done_count}/{len(all_codes)} | ✅{stats['success']} ❌{stats['fail']} ⚪{stats['empty']}")

    dt = round(time.time() - t0, 2)
    print(f"\n✅ 分钟线更新完成! 耗时: {dt}s")
    print(f"    统计: {stats}")


if __name__ == "__main__":
    run_stock_min_update()