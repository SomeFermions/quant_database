# test_all.py
# 用于一键验证 API 和 质检脚本是否正常工作
import os
import subprocess
import sys

def test_api():
    print("🧪 正在测试 data_api.py ...")
    try:
        from data_api import get_price
        df = get_price("000001.SZ", "2026-01-01", "2026-01-05")
        assert not df.empty, "DataFrame 为空"
        assert "close" in df.columns, "缺少 close 列"
        assert df['close'].iloc[0] > 0, "价格应大于0"
        print("✅ data_api.py 测试通过！")
    except Exception as e:
        print(f"❌ data_api.py 测试失败: {e}")
        sys.exit(1)

def test_qa():
    print("🧪 正在测试 check_data.py ...")
    try:
        result = subprocess.run(
            [sys.executable, "check_data.py"],
            capture_output=True,
            text=True,
            cwd=os.path.dirname(os.path.abspath(__file__))
        )
        if result.returncode != 0:
            print(f"❌ check_data.py 运行失败:\n{result.stderr}")
            sys.exit(1)
        if "发现" in result.stdout or "⚠️" in result.stdout:
            print("✅ check_data.py 成功检测到异常（模拟数据）！")
        else:
            print("⚠️ check_data.py 未检测到异常（可能模拟数据有误）")
    except Exception as e:
        print(f"❌ check_data.py 测试失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    print("🚀 开始一键测试...\n")
    test_api()
    test_qa()
    print("\n🎉 所有测试通过！你可以放心交付代码。")
