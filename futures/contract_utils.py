# contract_utils.py
import datetime
from dateutil.relativedelta import relativedelta

def get_delivery_date(year, month):
    """计算交割日：每月第三个周五"""
    first_day = datetime.date(year, month, 1)
    # weekday: 0=周一, 4=周五
    # 计算第一个周五的日期
    days_to_friday = (4 - first_day.weekday() + 7) % 7
    first_friday = first_day + datetime.timedelta(days=days_to_friday)
    # 第三个周五 = 第一个周五 + 14天
    return first_friday + datetime.timedelta(days=14)

def get_cffex_contracts(symbol="IF"):
    """
    返回当前交易日对应的4个主力合约：当月、下月、下季、隔季
    """
    today = datetime.date.today()
    # 如果你要测试历史某一天，可以解除下面这行的注释
    # today = datetime.date(2025, 12, 29) # 模拟穿越到未来测试

    delivery_date = get_delivery_date(today.year, today.month)
    
    # 逻辑：如果今天还在当月交割日(含)之前，基准月是本月；否则基准月是下个月
    if today <= delivery_date:
        base_date = today
    else:
        base_date = today + relativedelta(months=1)

    # 1. 当月 & 2. 下月
    m1 = base_date
    m2 = base_date + relativedelta(months=1)
    
    # 3. 下季 & 4. 隔季
    # 季月列表：3, 6, 9, 12
    quarter_months = []
    temp_date = m2 + relativedelta(months=1)
    
    # 往后找，直到找到两个季月
    while len(quarter_months) < 2:
        if temp_date.month in [3, 6, 9, 12]:
            quarter_months.append(temp_date)
        temp_date += relativedelta(months=1)
        
    all_months = [m1, m2] + quarter_months
    
    contracts = []
    for d in all_months:
        # 拼接代码：IF + 年份后两位 + 月份两位 -> IF2401
        code = f"{symbol}{str(d.year)[-2:]}{d.month:02d}"
        contracts.append(code)
        
    return contracts