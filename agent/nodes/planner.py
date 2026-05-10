from typing import List
from ..state import DataAnalysisState

# 任务规划提示词
PLANNER_PROMPT = """你是一个数据分析任务规划专家。将用户需求拆解为具体步骤。

步骤类型（可扩展）：
- load_data: 加载数据文件
- clean_data: 数据清洗（去重、缺失值处理）
- join_data: 合并多个数据表
- rename_columns: 重命名列
- handle_missing: 处理缺失值（填充或删除）
- filter_data: 数据筛选
- group_by: 分组聚合
- calculate: 计算统计量（均值、总和等）
- sort_data: 排序
- generate_chart: 生成图表
- format_output: 格式化输出

要求：
1. 始终以 load_data 开始（如果用户未指明文件，使用默认 data/sample_sales.csv）
2. 图表生成步骤应出现在计算/分组之后
3. 返回 JSON 数组，每个元素为 "步骤类型:参数" 形式（参数可选）

示例1：
需求: "分析 sales.csv，计算每月销售额并画柱状图"
输出: ["load_data:sales.csv", "group_by:月份", "calculate:销售额求和", "generate_chart:柱状图"]

示例2：
需求: "处理缺失值，然后按产品类别统计平均利润，画饼图"
输出: ["load_data:data.csv", "handle_missing", "group_by:产品类别", "calculate:平均利润", "generate_chart:饼图"]

示例3：
需求: "帮我合并两个CSV文件，重命名列'old'为'new'，再画折线图"
输出: ["load_data:file1.csv", "join_data:file2.csv", "rename_columns:old->new", "generate_chart:折线图"]

请直接返回 JSON 数组，不要有其他解释。

用户需求: {query}
"""

def planner_node(state: DataAnalysisState) -> DataAnalysisState:
    from langchain_openai import ChatOpenAI
    import os
    import json

    query = state["query"]
    data_file = state.get("data_file", "")

    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    if not api_key:
        steps = _default_planner(query, data_file)
        steps = _validate_and_reorder_steps(steps)
        return {**state, "planned_steps": steps}

    try:
        llm = ChatOpenAI(
            model=os.getenv("MODEL_NAME", "deepseek-chat"),
            api_key=api_key,
            base_url=base_url,
            temperature=0.3,
            max_tokens=500
        )
        prompt = PLANNER_PROMPT.format(query=query)
        response = llm.invoke(prompt)
        steps_text = response.content.strip()

        # 解析 JSON
        if steps_text.startswith("```"):
            lines = steps_text.split("\n")
            steps_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        steps = json.loads(steps_text)

        # 步骤校验和重排序
        steps = _validate_and_reorder_steps(steps, data_file)

        return {**state, "planned_steps": steps}

    except Exception as e:
        steps = _default_planner(query, data_file)
        steps = _validate_and_reorder_steps(steps)
        return {**state, "planned_steps": steps, "error": f"规划失败: {str(e)}"}


def _validate_and_reorder_steps(steps: List[str], default_data_file: str = "data/sample_sales.csv") -> List[str]:
    """
    步骤校验与顺序修正：
    1. 确保 load_data 为第一步（若无则插入）
    2. 确保 generate_chart 出现在 calculate/group_by 之后（若顺序颠倒则移动）
    3. 移除重复步骤
    """
    if not steps:
        steps = [f"load_data:{default_data_file}"]

    # 1. 处理 load_data：提取第一个 load_data 步骤，若没有则插入默认
    load_index = -1
    for i, step in enumerate(steps):
        if step.startswith("load_data"):
            load_index = i
            break
    if load_index == -1:
        # 没有 load_data，插入到开头
        steps.insert(0, f"load_data:{default_data_file}")
    elif load_index != 0:
        # 有 load_data 但不在第一位，移动到开头
        steps.pop(load_index)
        steps.insert(0, f"load_data:{default_data_file}")

    # 2. 处理 generate_chart 的顺序：应出现在任何 calculate / group_by 之后
    # 找到所有 calculate/group_by 的最大索引
    last_compute_index = -1
    chart_index = -1
    for i, step in enumerate(steps):
        if step.startswith("calculate") or step.startswith("group_by"):
            last_compute_index = max(last_compute_index, i)
        if step.startswith("generate_chart"):
            chart_index = i

    if chart_index != -1 and chart_index < last_compute_index:
        # 图表出现在计算之前，移动到计算之后
        steps.pop(chart_index)
        # 重新计算插入位置（原列表已变，需小心索引）
        # 简单方法：放到末尾（更安全）
        steps.append(step)

    # 3. 去除相邻重复步骤
    unique_steps = []
    for s in steps:
        if not unique_steps or s != unique_steps[-1]:
            unique_steps.append(s)
    return unique_steps


def _default_planner(query: str, data_file: str) -> List[str]:
    """默认规则规划（支持更多步骤类型）"""
    steps = []
    if data_file:
        steps.append(f"load_data:{data_file}")
    else:
        steps.append("load_data:data/sample_sales.csv")

    query_lower = query.lower()

    if any(kw in query_lower for kw in ["缺失", "missing", "空值"]):
        steps.append("handle_missing")
    if any(kw in query_lower for kw in ["去重", "重复"]):
        steps.append("clean_data")
    if any(kw in query_lower for kw in ["合并", "join"]):
        steps.append("join_data")
    if any(kw in query_lower for kw in ["重命名", "rename"]):
        steps.append("rename_columns")
    if any(kw in query_lower for kw in ["筛选", "过滤"]):
        steps.append("filter_data")
    if any(kw in query_lower for kw in ["排序", "sort"]):
        steps.append("sort_data")
    if any(kw in query_lower for kw in ["平均", "均值", "mean", "average"]):
        steps.append("calculate:平均值")
    if any(kw in query_lower for kw in ["总计", "求和", "sum", "total"]):
        steps.append("calculate:求和")
    if any(kw in query_lower for kw in ["月", "month"]):
        steps.append("group_by:月份")
    if any(kw in query_lower for kw in ["柱状图", "bar"]):
        steps.append("generate_chart:柱状图")
    if any(kw in query_lower for kw in ["折线图", "line"]):
        steps.append("generate_chart:折线图")
    if any(kw in query_lower for kw in ["饼图", "pie"]):
        steps.append("generate_chart:饼图")

    if not any("chart" in step for step in steps) and "图" not in query_lower:
        steps.append("generate_chart:柱状图")

    return steps


def _parse_steps_from_text(text: str) -> List[str]:
    """文本解析备用函数"""
    steps = []
    lines = text.strip().split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            continue
        for char in ["1.", "2.", "3.", "4.", "5.", "6.", "7.", "-", "*", " "]:
            line = line.strip(char)
        if line:
            steps.append(line)
    return steps if steps else ["load_data", "calculate", "generate_chart"]