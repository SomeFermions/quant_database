import sys
import os
import time
import pandas as pd
import taos

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

from config import DB_CONFIG

conn = taos.connect(**DB_CONFIG)
cursor = conn.cursor()

print("正在创建股票分钟线超级表...")

# 表名: stock_min
# Tags: code (代码), market (市场), freq (频率: 1m, 5m, 15m)
cursor.execute("""
    CREATE STABLE IF NOT EXISTS stock_min (
        ts TIMESTAMP,
        open DOUBLE,
        high DOUBLE,
        low DOUBLE,
        close DOUBLE,
        vol DOUBLE,
        amount DOUBLE,
        factor DOUBLE
    ) TAGS (
        code VARCHAR(20),
        market VARCHAR(10),
        freq VARCHAR(10)
    )
""")
print("✅ 超级表 stock_min 创建成功！")
conn.close()



