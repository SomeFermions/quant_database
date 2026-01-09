import taos

# 配置连接 (请根据你的 config.py 修改密码)
HOST = '172.16.20.240:6030'
USER = 'root'
PASS = 'taosdata'  # <--- 记得改成你的真实密码


def init_database():
    try:
        # 1. 连接 TDengine (此时还不指定数据库)
        conn = taos.connect(host=HOST, user=USER, password=PASS)
        cursor = conn.cursor()

        print("🔌 连接成功，开始初始化...")

        # 2. 建库 (适配 TDengine 3.0写法)
        # 注意：execute 只能执行单条 SQL，所以我们要分开写
        print("Checking Database...")
        cursor.execute("CREATE DATABASE IF NOT EXISTS quant_db PRECISION 'ms' KEEP 3650 DURATION 10 BUFFER 16")

        # 3. 切换数据库
        cursor.execute("USE quant_db")

        # 4. 建表：股票日线
        print("Creating Table: stock_daily...")
        cursor.execute("""
            CREATE STABLE IF NOT EXISTS stock_daily (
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
                market VARCHAR(10)
            )
        """)

        # 5. 建表：期货日线
        print("Creating Table: futures_daily...")
        cursor.execute("""
            CREATE STABLE IF NOT EXISTS futures_daily (
                ts TIMESTAMP,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                vol DOUBLE,
                amount DOUBLE,
                oi DOUBLE,
                settle DOUBLE
            ) TAGS (
                code VARCHAR(20),
                product VARCHAR(20)
            )
        """)

        # 6. 建表：日志表
        print("Creating Table: etl_log...")
        cursor.execute("""
            CREATE STABLE IF NOT EXISTS etl_log (
                ts TIMESTAMP,
                raw_count INT,
                cleaned_count INT,
                success_rate DOUBLE,
                status VARCHAR(10),
                error_msg VARCHAR(255)
            ) TAGS (
                task_name VARCHAR(50),
                runner VARCHAR(20)
            )
        """)

        cursor.close()
        conn.close()
        print("\n✅ 数据库初始化全部完成！(无报错)")

    except Exception as e:
        print(f"\n❌ 初始化失败: {e}")


if __name__ == "__main__":
    init_database()