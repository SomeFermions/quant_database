import sys
import os
import time
import pandas as pd
import akshare as ak
import taos
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

# === 架构融合：注入根目录路径 ===
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from config import DB_CONFIG
from stock.cleaner import clean_stock_df

# === 参数配置 ===
MAX_WORKERS = 4  # 股票数量多，并发数不宜过大
RETRIES = 2


def get_market_code(symbol):
    """
    根据代码判断市场 (用于 Tag)
    """
    if symbol.startswith(('60', '68')): return 'SH'
    if symbol.startswith(('00', '30')): return 'SZ'
    if symbol.startswith(('4', '8')): return 'BJ'
    return 'UNKNOWN'


def process_one_stock(conn, code):
    """
    处理单只股票：下载 -> 清洗 -> 入库
    """
    try:
        # 1. 动态计算开始日期：只取最近 5 天 (覆盖周末和节假日)
        # 这样每次 Crontab 跑的时候，只会下载极少的数据，速度极快
        start_dt = (datetime.now() - timedelta(days=5)).strftime("%Y%m%d")
        end_dt = datetime.now().strftime("%Y%m%d")

        # 2. 调用接口
        # 注意：这里所有的代码都必须在 try 内部缩进
        df_raw = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=start_dt,
            end_date=end_dt,
            adjust="qfq"
        )

        # --- 报错的源头修正：必须保持缩进 ---
        if df_raw is None or df_raw.empty:
            return "empty"

        # 3. 清洗
        df = clean_stock_df(df_raw)
        if df.empty:
            return "empty_after_clean"

        # 再次截取，确保只入库最近的数据（例如最近3天）
        latest_df = df.tail(5)

        # 4. 入库
        # 建立线程内独立连接 (Taos-python 线程安全最佳实践)
        local_conn = taos.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database']
        )
        cursor = local_conn.cursor()

        market = get_market_code(code)
        table_name = f"stock_{market}_{code}"  # 子表名: stock_SH_600000

        # 构造批量插入 SQL
        head_sql = f"INSERT INTO {table_name} USING stock_daily TAGS ('{code}', '{market}') VALUES "

        vals = []
        for _, row in latest_df.iterrows():
            ts = row['ts'].strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            # 字段顺序: ts, open, high, low, close, vol, amount, factor
            val = f"('{ts}', {row['open']}, {row['high']}, {row['low']}, {row['close']}, {row['vol']}, {row['amount']}, 0)"
            vals.append(val)

        if vals:
            sql = head_sql + " ".join(vals)
            cursor.execute(sql)

        local_conn.close()
        return "success"

    except Exception as e:
        # except 必须和 try 对齐
        # print(f"Error {code}: {e}") # 调试时打开
        return "fail"


def run_stock_update():
    """
    主控函数，供 main_runner.py 调用
    返回: dict 统计信息
    """
    print("🚀 开始执行 A股日线增量更新...")
    t0 = time.time()

    # 1. 获取所有股票列表
    try:
        df_list = ak.stock_info_a_code_name()
        all_codes = df_list['code'].tolist()
        print(f"    📋 获取到 {len(all_codes)} 只股票，准备更新...")
    except Exception as e:
        print(f"    ❌ 获取股票列表失败: {e}")
        return {"status": "fail", "msg": str(e)}

    # 2. 并发执行
    stats = {"total": len(all_codes), "success": 0, "fail": 0, "empty": 0}

    # 进度计数
    done_count = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # 提交所有任务
        future_to_code = {executor.submit(process_one_stock, None, code): code for code in all_codes}

        for future in as_completed(future_to_code):
            res = future.result()
            if res == "success":
                stats["success"] += 1
            elif res == "fail":
                stats["fail"] += 1
            else:
                stats["empty"] += 1

            done_count += 1
            # 进度条
            if done_count % 100 == 0:
                print(f"    进度: {done_count}/{len(all_codes)} | ✅ {stats['success']} ❌ {stats['fail']}")

    duration = round(time.time() - t0, 2)
    print(f"✅ 股票更新完成，耗时 {duration}s. 统计: {stats}")
    return stats


if __name__ == "__main__":
    # 单独运行时测试
    run_stock_update()