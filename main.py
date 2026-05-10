"""
命令行入口
"""
import argparse
import os
import sys
from dotenv import load_dotenv
import traceback  # 新增：用于打印完整报错堆栈

# 加载环境变量
load_dotenv()

from agent.state import create_initial_state
from agent.graph import compile_workflow


def main():
    parser = argparse.ArgumentParser(
        description="基于 LangGraph 的数据分析智能体"
    )
    parser.add_argument(
        "query",
        nargs="*",
        help="数据分析查询"
    )
    parser.add_argument(
        "--file", "-f",
        default="data/sales.csv",
        help="数据文件路径"
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="交互模式"
    )

    args = parser.parse_args()

    # 构建查询字符串
    if args.query:
        query = " ".join(args.query)
    else:
        query = None

    # 交互模式
    if args.interactive or query is None:
        print("📊 数据分析智能体 (输入 'quit' 或 'exit' 退出)")
        print("-" * 50)

        while True:
            try:
                query = input("\n请输入分析需求: ").strip()

                if query.lower() in ["quit", "exit", "q"]:
                    print("再见!")
                    break

                if not query:
                    continue

                print("\n⏳ 分析中...\n")
                result = run_analysis(query, args.file)
                print(result)

            except KeyboardInterrupt:
                print("\n\n再见!")
                break
    else:
        # 单次查询
        result = run_analysis(query, args.file)
        print(result)


def run_analysis(query: str, data_file: str) -> str:
    """
    运行分析

    Args:
        query: 用户查询
        data_file: 数据文件路径

    Returns:
        分析结果
    """
    try:
        # 修复：将文件路径转换为绝对路径
        abs_data_file = os.path.abspath(data_file)

        # 创建初始状态
        initial_state = create_initial_state(
            query=query,
            data_file=abs_data_file
        )

        # 编译并执行工作流
        workflow = compile_workflow()
        result = workflow.invoke(initial_state)

        # 返回响应
        response = result.get("response", "分析完成，无结果输出")

        # 检查是否有图表
        chart_image = result.get("chart_image", "")
        if chart_image:
            response += "\n\n📈 [图表已生成，可在 Streamlit 界面查看]"

        return response

    except Exception as e:
        # 修改：打印完整报错堆栈
        print("❌ 完整报错信息如下：")
        print(traceback.format_exc())
        return f"❌ 分析失败: {str(e)}"


if __name__ == "__main__":
    main()