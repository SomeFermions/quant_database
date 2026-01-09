# Quant Data Middle Platform (量化数据中台)

## 📌 项目简介
本项目是一个轻量级的量化数据 ETL 系统，负责从互联网（Akshare/Eastmoney/Sina）采集股票与期货的日线及高频分钟线数据，清洗后存入 TDengine 时序数据库，并提供自动化的数据质量监控看板。

## 🛠 技术栈
- **语言**: Python 3.8+
- **数据库**: TDengine (Time-Series Database)
- **数据源**: Akshare
- **监控**: Streamlit

## 📂 项目结构
```text
├── main_runner.py          # [入口] 每日收盘后批处理总控脚本
├── check_data.py           # [质检] 数据质量检查与报告生成
├── dashboard.py            # [看板] Streamlit 可视化监控
├── config.py               # [配置] 数据库连接配置
├── requirements.txt        # [依赖] 项目依赖包
├── stock/                  # [模块] 股票相关 (增量更新/历史回溯)
│   ├── sync_increment.py
│   └── sync_stock_min.py
└── futures/                # [模块] 期货相关 (主力拼接/分钟线)
    ├── sync_futures_daily.py
    └── sync_futures_min.py


