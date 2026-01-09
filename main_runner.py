import sys
import os
import time
import logging
from datetime import datetime

# === 1. 环境设置 ===
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

# 导入各模块任务
try:
    from stock.sync_increment_to_td import run_stock_update
    from futures.sync_futures_daily import main as run_futures_daily
    # 新增的股指模块
    from index.sync_index_increment import run_index_update
except ImportError as e:
    print(f"❌ 模块导入失败，请检查目录结构: {e}")
    sys.exit(1)

# === 核心修复点 ===
# 之前是 from check_data import main ... (这是错的)
# 现在改成引用 generate_report
try:
    import check_data
    from check_data import generate_report as run_qa_check
    HAS_QA = True
except ImportError as e:
    print(f"⚠️ 无法导入质检模块 (check_data): {e}")
    # 打印一下当前目录文件，方便调试
    print(f"当前目录文件: {os.listdir(current_dir)}")
    HAS_QA = False

# === 2. 日志配置 ===
log_dir = os.path.join(current_dir, "logs")
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, f"daily_runner_{datetime.now().strftime('%Y%m%d')}.log")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)

def run_task(task_name, func):
    """通用任务执行器"""
    logging.info(f"========== 开始执行: {task_name} ==========")
    t0 = time.time()
    try:
        func()
        logging.info(f"✅ {task_name} 执行成功 (耗时 {time.time() - t0:.2f}s)")
    except Exception as e:
        logging.error(f"❌ {task_name} 执行失败: {e}", exc_info=True)

def main():
    logging.info("🚀 === 每日收盘数据批处理开始 ===")
    total_t0 = time.time()

    # --- 1. A股 日线增量更新 ---
    run_task("股票日线增量更新", run_stock_update)

    # --- 2. 期货 日线更新 ---
    run_task("期货日线更新", run_futures_daily)

    # --- 3. 股指 日线更新 (新增) ---
    run_task("股指日线更新", run_index_update)

    # --- 4. 数据质量检查 (QA) ---
    if HAS_QA:
        run_task("数据质量检查", run_qa_check)
    else:
        logging.warning("⚠️ 跳过质检步骤（模块未找到）")

    total_time = time.time() - total_t0
    logging.info(f"🏁 === 批处理结束，总耗时: {total_time:.2f}s ===")

if __name__ == "__main__":
    main()