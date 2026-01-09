import os

# 定义项目结构
structure = {
    "logs": {},  # 存放运行日志
    "reports": {},  # 存放 D 生成的 CSV 报告
    "stock": {},  # Member B 的地盘
    "futures": {},  # Member C 的地盘
    "tools": {},  # Member D 的地盘 (data_api, check_data)
    "scripts": {},  # 存放 Shell 脚本
}


def create_structure(base_path, struct):
    for name, content in struct.items():
        path = os.path.join(base_path, name)
        if not os.path.exists(path):
            os.makedirs(path)
            print(f"[OK] Created directory: {path}")

            # 在每个代码包里创建 __init__.py，方便 Python 互相引用
            if name in ["stock", "futures", "tools"]:
                open(os.path.join(path, "__init__.py"), 'a').close()
                print(f"  -> Created __init__.py in {name}")


if __name__ == "__main__":
    # 在当前目录创建
    create_structure(".", structure)
    print("\n✅ 项目骨架初始化完成！")