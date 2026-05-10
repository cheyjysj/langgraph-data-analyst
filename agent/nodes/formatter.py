"""
结果格式化节点
"""
from ..state import DataAnalysisState


def formatter_node(state: DataAnalysisState) -> DataAnalysisState:
    """
    结果格式化节点：将执行结果格式化为最终回复
    
    Args:
        state: 当前状态
    
    Returns:
        更新后的状态，包含 response
    """
    query = state.get("query", "")
    execution_success = state.get("execution_success", False)
    execution_output = state.get("execution_output", "")
    chart_image = state.get("chart_image", "")
    error = state.get("error", "")
    retry_count = state.get("retry_count", 0)
    steps = state.get("planned_steps", [])
    
    # 构建响应
    response_parts = []
    
    # 添加执行信息
    if execution_success:
        response_parts.append("**分析完成！**\n")
    else:
        if retry_count > 0:
            response_parts.append(f"**执行遇到问题**（已重试 {retry_count} 次）\n")
        else:
            response_parts.append("**执行失败**\n")
    
    # 添加查询信息
    response_parts.append(f"**需求**: {query}\n")
    
    # 添加执行步骤
    if steps:
        response_parts.append(f"**执行步骤**: {' → '.join(steps)}\n")
    
    # 添加输出
    if execution_output:
        response_parts.append(f"\n**分析结果**:\n```\n{execution_output}\n```")
    
    # 添加错误信息
    if error and not execution_success:
        response_parts.append(f"\n**错误信息**:\n{error}\n")
    
    # 添加图表
    if chart_image:
        response_parts.append("\n**可视化图表**:\n")
        response_parts.append(f"[IMAGE:{chart_image}]")
    
    # 添加提示
    if not execution_success and retry_count >= state.get("max_retries", 3):
        response_parts.append("\n\n**提示**: 请尝试简化您的分析需求，或检查数据文件是否正确。")

    response = "".join(response_parts)
    
    return {
        **state,
        "response": response
    }


def format_markdown_response(state: DataAnalysisState) -> str:
    """
    格式化 Markdown 响应（用于纯文本输出）
    
    Args:
        state: 当前状态
    
    Returns:
        Markdown 格式的响应字符串
    """
    return state.get("response", "无结果")
