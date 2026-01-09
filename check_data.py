import os
import sys
import pandas as pd
import logging
import taos
from datetime import datetime

# === 配置区域 ===
TEST_MODE = False

# 引入配置
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

try:
    from config import DB_CONFIG
except ImportError:
    # 兜底配置
    DB_CONFIG = {
        'host': 'localhost',
        'user': 'root',
        'password': 'taosdata',
        'database': 'quant_db'
    }

# 日志配置
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)


def get_real_data_stats():
    """
    连接 TDengine，查询今日入库的数据统计 (股票 + 期货 + 股指)
    """
    try:
        conn = taos.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # 定义查询时间范围 (今天 00:00:00 之后)
        today_str = datetime.now().strftime("%Y-%m-%d 00:00:00")

        stats = {}

        # 1. 查询股票 (stock_daily)
        try:
            cursor.execute(f"SELECT count(*) FROM stock_daily WHERE ts >= '{today_str}'")
            res = cursor.fetchone()
            stats['stock_count'] = res[0] if res else 0
        except Exception as e:
            logging.warning(f"查询股票表失败: {e}")
            stats['stock_count'] = 0

        # 2. 查询期货 (futures_daily)
        try:
            cursor.execute(f"SELECT count(*) FROM futures_daily WHERE ts >= '{today_str}'")
            res = cursor.fetchone()
            stats['futures_count'] = res[0] if res else 0
        except Exception as e:
            logging.warning(f"查询期货表失败: {e}")
            stats['futures_count'] = 0

        # 3. === 新增: 查询股指 (index_daily) ===
        try:
            cursor.execute(f"SELECT count(*) FROM index_daily WHERE ts >= '{today_str}'")
            res = cursor.fetchone()
            stats['index_count'] = res[0] if res else 0
        except Exception as e:
            logging.warning(f"查询股指表失败 (可能尚未建表): {e}")
            stats['index_count'] = 0

        conn.close()
        return stats

    except Exception as e:
        logging.error(f"连接数据库失败: {e}")
        return {'stock_count': 0, 'futures_count': 0, 'index_count': 0, 'error': str(e)}


def generate_report():
    logging.info("🕵️ 开始执行全量数据质检...")

    if TEST_MODE:
        data = {'stock_count': 1000, 'futures_count': 50, 'index_count': 5}
    else:
        data = get_real_data_stats()

    logging.info(f"📊 统计结果: {data}")

    # 生成报告 DataFrame (新增了一列 '股指今日更新数')
    report_data = {
        "报告时间": [datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
        "股票今日更新数": [data.get('stock_count', 0)],
        "期货今日更新数": [data.get('futures_count', 0)],
        "股指今日更新数": [data.get('index_count', 0)],  # <--- 新增
        "数据库状态": ["正常" if 'error' not in data else "异常"],
        "备注": [data.get('error', '运行平稳')]
    }
    df_report = pd.DataFrame(report_data)

    # 保存路径
    report_dir = os.path.join(current_dir, "reports")
    os.makedirs(report_dir, exist_ok=True)

    file_name = f"{datetime.now().strftime('%Y-%m-%d')}_quality_report.csv"
    file_path = os.path.join(report_dir, file_name)

    df_report.to_csv(file_path, index=False, encoding="utf-8-sig")
    logging.info(f"✅ 质检报告已更新: {file_path}")


if __name__ == "__main__":
    generate_report()