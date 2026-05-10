import os
from typing import Literal
from ..state import DataAnalysisState


# 意图分类提示词（轻量级，只返回一个词）
INTENT_PROMPT = """判断用户的问题是否属于数据分析任务。

数据分析任务包括：处理CSV/Excel、统计计算、生成图表、数据清洗、聚合、筛选、排序等。
其他日常对话不属于数据分析。

用户问题: {query}

只返回 "data_analysis" 或 "general_chat"，不要有其他内容。"""


def router_node(state: DataAnalysisState) -> DataAnalysisState:
    """
    路由器节点：使用 LLM 识别用户意图，若不可用则回退到关键词匹配
    """
    query = state["query"].lower()
    intent = "general_chat"

    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    # 优先尝试 LLM 分类（轻量级，temperature=0）
    if api_key:
        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=os.getenv("MODEL_NAME", "deepseek-chat"),
                api_key=api_key,
                base_url=base_url,
                temperature=0,
                max_tokens=10
            )
            prompt = INTENT_PROMPT.format(query=query)
            response = llm.invoke(prompt)
            label = response.content.strip().lower()
            if label == "data_analysis":
                intent = "data_analysis"
            else:
                intent = "general_chat"
        except Exception:
            # LLM 调用失败，回退到关键词规则
            intent = _rule_based_intent(query)
    else:
        # 无 API key，使用规则
        intent = _rule_based_intent(query)

    return {
        **state,
        "intent": intent
    }


def _rule_based_intent(query: str) -> str:
    """关键词匹配的意图识别（原有逻辑）"""
    data_keywords = [
        "分析", "计算", "统计", "图表", "图", "柱状图", "折线图", "饼图",
        "csv", "excel", "数据", "销售额", "利润", "增长", "趋势",
        "平均", "总计", "求和", "占比", "对比", "排序", "筛选",
        "draw", "plot", "chart", "graph", "analyze", "calculate",
        "statistics", "average", "sum", "total", "percentage",
    ]
    file_patterns = [".csv", ".xlsx", ".xls", "文件", "数据文件", "读取", "加载", "导入"]

    is_data_task = any(kw in query for kw in data_keywords)
    has_file_ref = any(p in query for p in file_patterns)

    return "data_analysis" if (is_data_task or has_file_ref) else "general_chat"


def should_analyze_data(state: DataAnalysisState) -> Literal["planner", "__end__"]:
    if state["intent"] == "data_analysis":
        return "planner"
    else:
        return "__end__"