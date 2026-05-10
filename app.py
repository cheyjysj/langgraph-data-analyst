"""
Streamlit 前端应用
"""
import streamlit as st
import os
import sys
import base64
import traceback  # 新增：用于打印完整报错堆栈
from io import BytesIO

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.state import create_initial_state
from agent.graph import compile_workflow


def init_session_state():
    """初始化会话状态"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "workflow" not in st.session_state:
        st.session_state.workflow = None
    if "data_file" not in st.session_state:
        st.session_state.data_file = "data/sales.csv"


def get_workflow():
    """获取编译后的工作流"""
    if st.session_state.workflow is None:
        st.session_state.workflow = compile_workflow()
    return st.session_state.workflow


def extract_image_from_response(response: str) -> tuple:
    """从响应中提取图片和文本"""
    if "[IMAGE:" in response:
        parts = response.split("[IMAGE:")
        text = parts[0]
        image_part = parts[1].split("]")[0] if "]" in parts[1] else parts[1]
        return text, image_part
    return response, ""


def render_markdown_with_image(text: str):
    """渲染 Markdown 文本"""
    lines = text.split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            st.write("")
            continue

        if line.startswith("### "):
            st.subheader(line[4:])
        elif line.startswith("## "):
            st.markdown(f"**{line[3:]}**")
        elif line.startswith("**") and line.endswith("**"):
            st.markdown(line)
        else:
            st.markdown(line)


def display_chart_from_base64(chart_base64: str):
    """显示 base64 编码的图表"""
    if chart_base64:
        try:
            image_data = base64.b64decode(chart_base64)
            st.image(image_data, use_container_width=True)
        except Exception as e:
            st.error(f"图片显示失败: {str(e)}")


def main():
    st.set_page_config(
        page_title="数据分析智能体",
        page_icon="📊",
        layout="wide"
    )

    init_session_state()

    st.title("📊 基于 LangGraph 的数据分析智能体")
    st.markdown("*Code Interpreter - 自然语言驱动的数据分析助手*")

    with st.sidebar:
        st.header("⚙️ 设置")

        st.subheader("📁 数据文件")
        uploaded_file = st.file_uploader(
            "上传 CSV 文件",
            type=["csv"],
            help="支持 CSV 格式的数据文件"
        )

        if uploaded_file is not None:
            save_dir = os.path.join(os.path.dirname(__file__), "data")
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, uploaded_file.name)

            with open(save_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            st.session_state.data_file = save_path
            st.success(f"已加载: {uploaded_file.name}")
        else:
            st.info("使用示例数据: data/sales.csv")

        st.subheader("🔑 API 配置")
        api_key = st.text_input(
            "DeepSeek API Key",
            type="password",
            value=os.getenv("DEEPSEEK_API_KEY", ""),
            help="输入你的 DeepSeek API Key"
        )
        if api_key:
            os.environ["DEEPSEEK_API_KEY"] = api_key
            os.environ["DEEPSEEK_BASE_URL"] = st.text_input(
                "API Base URL",
                value="https://api.deepseek.com"
            )

        st.markdown("---")
        st.markdown("""
        ### 💡 使用说明
        
        1. 上传你的 CSV 数据文件（或使用示例数据）
        2. 输入分析需求，如：
           - "计算月均销售额并画柱状图"
           - "分析季度利润趋势"
           - "对比不同区域的业绩"
        3. 点击发送，智能体将自动完成分析
        """)

    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("💬 对话")

        for message in st.session_state.messages:
            role = message["role"]
            content = message["content"]

            with st.chat_message(role):
                if role == "user":
                    st.write(content)
                else:
                    text, image = extract_image_from_response(content)
                    render_markdown_with_image(text)
                    if image:
                        display_chart_from_base64(image)

    with col2:
        st.subheader("📝 示例问题")
        suggestions = [
            "计算月均销售额并画柱状图",
            "分析季度利润变化趋势",
            "对比各产品类别销量",
            "计算总销售额和平均利润",
            "按月份展示销售数据"
        ]

        for suggestion in suggestions:
            if st.button(suggestion, key=f"sug_{suggestion}"):
                st.session_state.current_input = suggestion

    st.markdown("---")

    if "current_input" in st.session_state:
        default_input = st.session_state.current_input
        del st.session_state.current_input
    else:
        default_input = ""

    user_input = st.text_input(
        "输入你的分析需求:",
        value=default_input,
        placeholder="例如：帮我分析 sales.csv，计算每月销售额并绘制折线图",
        key="user_input"
    )

    send_button = st.button("🚀 发送", type="primary")

    if send_button and user_input:
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        with st.chat_message("user"):
            st.write(user_input)

        with st.chat_message("assistant"):
            with st.spinner("🤔 智能体思考中..."):
                try:
                    # 修复：将文件路径转换为绝对路径，防止代码执行时找不到文件
                    abs_data_file = os.path.abspath(st.session_state.data_file)

                    initial_state = create_initial_state(
                        query=user_input,
                        data_file=abs_data_file
                    )

                    workflow = get_workflow()
                    result = workflow.invoke(initial_state)

                    response = result.get("response", "分析完成，无结果输出")

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response
                    })

                    text, image = extract_image_from_response(response)
                    render_markdown_with_image(text)
                    if image:
                        display_chart_from_base64(image)

                except Exception as e:
                    # 修改：打印完整的报错堆栈到控制台，方便排查问题
                    print("❌ 完整报错信息如下：")
                    print(traceback.format_exc())

                    error_msg = f"❌ 分析失败: {str(e)}"
                    st.error(error_msg)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": error_msg
                    })

        st.rerun()


if __name__ == "__main__":
    main()