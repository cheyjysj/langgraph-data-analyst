"""
LangGraph 工作流定义
"""
from langgraph.graph import StateGraph, END
from typing import Literal

from .state import DataAnalysisState
from .nodes import (
    router_node,
    planner_node,
    code_generator_node,
    executor_node,
    reflector_node,
    formatter_node
)


def create_workflow() -> StateGraph:
    """
    创建数据分析智能体工作流
    
    工作流程：
    1. router: 识别意图
    2. planner: 规划任务步骤
    3. code_generator: 生成 Python 代码
    4. executor: 执行代码
    5. reflector: 错误修正（循环）
    6. formatter: 格式化结果
    
    Returns:
        未编译的 StateGraph
    """
    # 创建状态图
    workflow = StateGraph(DataAnalysisState)
    
    # 添加节点
    workflow.add_node("router", router_node)
    workflow.add_node("planner", planner_node)
    workflow.add_node("code_generator", code_generator_node)
    workflow.add_node("executor", executor_node)
    workflow.add_node("reflector", reflector_node)
    workflow.add_node("formatter", formatter_node)
    
    # 设置入口点
    workflow.set_entry_point("router")
    
    # 添加边
    # router -> planner 或 router -> end
    workflow.add_conditional_edges(
        "router",
        route_to_planner_or_end,
        {
            "planner": "planner",
            "END": END
        }
    )
    
    # planner -> code_generator
    workflow.add_edge("planner", "code_generator")
    
    # code_generator -> executor
    workflow.add_edge("code_generator", "executor")
    
    # executor -> reflector 或 formatter（条件边）
    workflow.add_conditional_edges(
        "executor",
        should_retry_or_continue,
        {
            "reflector": "reflector",
            "formatter": "formatter"
        }
    )
    
    # reflector -> executor（循环）
    workflow.add_edge("reflector", "executor")
    
    # formatter -> END
    workflow.add_edge("formatter", END)
    
    return workflow


def route_to_planner_or_end(state: DataAnalysisState) -> Literal["planner", "__end__"]:
    """
    条件判断：是否进入数据分析流程
    
    Args:
        state: 当前状态
    
    Returns:
        "planner" 或 "__end__"
    """
    if state.get("intent") == "data_analysis":
        return "planner"
    return "__end__"


def should_retry_or_continue(state: DataAnalysisState) -> Literal["reflector", "formatter"]:
    """
    条件判断：是否需要重试
    
    Args:
        state: 当前状态
    
    Returns:
        "reflector" 如果需要重试，否则 "formatter"
    """
    if not state.get("execution_success", False):
        retry_count = state.get("retry_count", 0)
        max_retries = state.get("max_retries", 3)
        
        if retry_count < max_retries:
            return "reflector"
    
    return "formatter"


def compile_workflow():
    """
    编译工作流
    
    Returns:
        可执行的编译图
    """
    workflow = create_workflow()
    return workflow.compile()