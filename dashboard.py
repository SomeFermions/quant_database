import streamlit as st
import pandas as pd
import os

st.set_page_config(page_title="量化数据中台监控", layout="wide")

st.title("📊 量化数据中台状态监控")

# 路径必须和 check_data.py 一致
reports_dir = os.path.expanduser("~/aq_data_project/reports")

if not os.path.exists(reports_dir):
    st.warning("⏳ 等待第一次质检报告生成中...")
else:
    # 找最新的 CSV
    files = [f for f in os.listdir(reports_dir) if f.endswith(".csv")]
    if not files:
        st.warning("📂 报告目录为空")
    else:
        files.sort(reverse=True)  # 最新日期排前面
        latest_file = files[0]

        st.success(f"📅 最新数据快照: {latest_file.split('_')[0]}")

        # 读取

        try:
            df = pd.read_csv(os.path.join(reports_dir, latest_file))

            # === 修改这里：从3列变成4列，或者调整布局 ===
            col1, col2, col3, col4 = st.columns(4)

            # 获取数值 (使用 .get 安全获取，防止旧报告没有这一列报错)
            stock_count = df.iloc[0].get("股票今日更新数", 0)
            fut_count = df.iloc[0].get("期货今日更新数", 0)
            idx_count = df.iloc[0].get("股指今日更新数", 0)  # <--- 新增
            status = df.iloc[0].get("数据库状态", "未知")

            col1.metric("📈 A股新增", stock_count)
            col2.metric("🚀 期货新增", fut_count)
            col3.metric("📊 股指新增", idx_count)  # <--- 新增展示
            col4.metric("💾 数据库状态", status)

            st.markdown("---")
            st.subheader("📋 详细报告")
            st.dataframe(df, use_container_width=True)

        except Exception as e:
            st.error(f"解析报告失败: {e}")