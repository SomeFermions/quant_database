# data_api.py
# ========================================================
# 🚦 测试模式开关：
#   - 测试时：TEST_MODE = True （使用模拟数据）
#   - 正式时：TEST_MODE = False（连接真实 TDEngine）
# ========================================================
TEST_MODE = False

import pandas as pd

if not TEST_MODE:
    import taos

class TDEngineDataAPI:
    def __init__(self, host="127.0.0.1", user="root", password="taosdata", database="stock_db"):
        if not TEST_MODE:
            self.conn = taos.connect(host=host, user=user, password=password, database=database)
        else:
            self.conn = None

    def get_price(self, code, start_date, end_date):
        if TEST_MODE:
            return self._mock_get_price(code, start_date, end_date)
        else:
            # 正式逻辑：查询 TDEngine
            if code.endswith('.SZ') or code.endswith('.SH') or code in ['000001.SH', '399001.SZ']:
                table_name = "stock_daily"
            elif code.endswith('.CFE'):
                table_name = "futures_daily"
            else:
                raise ValueError(f"Unsupported code: {code}")

            sql = f"""
            SELECT date, open, high, low, close, volume
            FROM {table_name}
            WHERE code = '{code}' AND date >= '{start_date}' AND date <= '{end_date}'
            ORDER BY date
            """
            cursor = self.conn.cursor()
            cursor.execute(sql)
            columns = [desc[0] for desc in cursor.description]
            data = cursor.fetchall()
            df = pd.DataFrame(data, columns=columns)
            df['date'] = pd.to_datetime(df['date'])
            return df

    def _mock_get_price(self, code, start_date, end_date):
        """模拟返回数据"""
        dates = pd.date_range(start=start_date, end=end_date, freq='D')
        n = len(dates)
        # 模拟价格：开盘10，每天微涨
        open_price = [10.0 + i * 0.1 for i in range(n)]
        df = pd.DataFrame({
            'date': dates,
            'open': open_price,
            'high': [o + 0.5 for o in open_price],
            'low': [o - 0.3 for o in open_price],
            'close': [o + 0.2 for o in open_price],
            'volume': [1000000] * n
        })
        return df

def get_price(code, start_date, end_date):
    api = TDEngineDataAPI()
    return api.get_price(code, start_date, end_date)
