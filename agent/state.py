"""
Agent 状态定义
"""
from typing import TypedDict, Annotated, Sequence
from langgraph.graph import add_messages
from datetime import datetime


class AgentState(TypedDict):
    """
    主 Agent 状态定义
    """
    # 对话历史
    messages: Annotated[Sequence[dict], add_messages]
    
    # 用户当前输入
    input: str
    
    # 意图识别结果
    intent: str
    
    # 任务规划步骤
    steps: list[str]
    
    # 当前步骤索引
    current_step: int
    
    # 是否继续执行
    should_continue: bool


class DataAnalysisState(TypedDict):
    """
    数据分析任务状态定义
    """
    # 用户查询
    query: str
    
    # 意图类型: data_analysis, general_chat, unknown
    intent: str
    
    # 规划的任务步骤
    planned_steps: list[str]
    
    # LLM 生成的 Python 代码
    generated_code: str
    
    # 代码执行输出
    execution_output: str
    
    # 生成的图表 (base64 编码)
    chart_image: str
    
    # 错误信息
    error: str
    
    # 重试计数
    retry_count: int
    
    # 最大重试次数
    max_retries: int
    
    # 执行是否成功
    execution_success: bool
    
    # 最终回复消息
    response: str
    
    # 时间戳
    timestamp: str
    
    # 数据文件路径
    data_file: str
    
    # 中间结果 (用于在节点间传递数据)
    intermediate_result: dict


def create_initial_state(
    query: str,
    data_file: str = "",
    max_retries: int = 3
) -> DataAnalysisState:
    """
    创建初始状态
    
    Args:
        query: 用户查询
        data_file: 数据文件路径
        max_retries: 最大重试次数
    
    Returns:
        初始状态字典
    """
    return DataAnalysisState(
        query=query,
        intent="",
        planned_steps=[],
        generated_code="",
        execution_output="",
        chart_image="",
        error="",
        retry_count=0,
        max_retries=max_retries,
        execution_success=False,
        response="",
        timestamp=datetime.now().isoformat(),
        data_file=data_file,
        intermediate_result={}
    )
