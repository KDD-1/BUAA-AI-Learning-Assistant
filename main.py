"""
项目主入口模块
=============
北京航空航天大学《人工智能导论》课程大作业
——《基于大语言模型的北航课程学习智能助手设计与实现》

启动方式：
    python main.py

运行环境要求：
    - Python 3.10+
    - openai >= 1.0.0
    - 有效的 DeepSeek API Key
"""

import sys
import os

# 确保项目根目录在 Python 搜索路径中
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)


def check_dependencies():
    """检查必要的依赖包是否已安装。

    Returns:
        bool: 所有依赖满足返回 True，否则返回 False
    """
    missing = []

    # 检查 tkinter（Python 标准库自带，但某些发行版可能缺失）
    try:
        import tkinter
    except ImportError:
        missing.append("tkinter（Python 标准库，请确认 Python 安装完整）")

    # 检查 openai 包
    try:
        import openai
    except ImportError:
        missing.append("openai（请运行：pip install openai）")

    if missing:
        print("=" * 60)
        print("⚠️  缺少以下依赖：")
        for m in missing:
            print(f"   • {m}")
        print("=" * 60)
        print("请运行以下命令安装依赖：")
        print("   pip install -r requirements.txt")
        print("=" * 60)
        return False

    return True


def check_api_key():
    """检查 DeepSeek API Key 是否已配置。

    Returns:
        bool: API Key 有效返回 True
    """
    from config import API_KEY

    if not API_KEY or API_KEY == "sk-your-deepseek-api-key-here":
        print("=" * 60)
        print("⚠️  未检测到有效的 DeepSeek API Key！")
        print()
        print("📌 配置方法（任选其一）：")
        print("   1. 编辑 config.py，将 API_KEY 设置为您的真实 Key")
        print("   2. 设置环境变量：")
        print("      Windows: set DEEPSEEK_API_KEY=your-key")
        print("      Linux/Mac: export DEEPSEEK_API_KEY=your-key")
        print()
        print("🔗 获取 API Key：https://platform.deepseek.com/api_keys")
        print("=" * 60)
        return False

    return True


def main():
    """应用程序主入口 —— 检查环境、启动 GUI。"""
    print("=" * 60)
    print("  📚 北航 AI 学习助手")
    print("  《基于大语言模型的北航课程学习智能助手》")
    print("  北京航空航天大学 · 人工智能导论课程大作业")
    print("=" * 60)
    print()

    # 检查运行环境
    if not check_dependencies():
        input("\n按任意键退出...")
        sys.exit(1)

    check_api_key()  # 仅提醒，不阻止启动（用户可在 GUI 中看到详细错误）

    # 启动 GUI 应用
    from gui import run_app
    run_app()


if __name__ == "__main__":
    main()
