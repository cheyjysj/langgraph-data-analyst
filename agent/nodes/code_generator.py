"""
代码生成节点（增强版：自适应列名，无需硬编码）
"""
from typing import Dict, List
from ..state import DataAnalysisState
import pandas as pd
import os

# 代码生成提示词（已包含对新步骤类型的描述）
CODE_GENERATOR_PROMPT = """你是一个数据分析代码生成专家。根据用户需求生成 Python 代码。

## 用户需求
{query}

## 数据文件
{data_file}

## 数据列名（真实存在）
{columns}

## 执行步骤
{steps}

## 重要：列名映射规则
- 日期/date/时间 → 使用数据中的 "{date_col}" 列
- 销售额/sales/金额 → 使用数据中的 "{sales_col}" 列
- 产品/类别/category → 使用数据中的 "{product_col}" 列

## 图表输出要求
1. 图表必须通过 print("[IMAGE:" + base64字符串 + "]") 输出
2. 图表必须保存到全局变量 _last_fig: _last_fig = fig

## 其他要求
1. 使用 pandas 读取和处理数据，编码使用 gbk（中文数据）
2. 严格按照给定的执行步骤顺序编写代码
3. 代码可直接执行，包含必要的 import 语句
4. 确保图表在无显示器环境下工作（matplotlib.use('Agg')）
5. 在代码最后，必须使用 print() 打印出最终的分析结果

请只返回代码，不要有其他解释："""


def code_generator_node(state: DataAnalysisState) -> DataAnalysisState:
    """
    代码生成节点：根据规划和需求生成 Python 代码
    """
    from langchain_openai import ChatOpenAI
    import os

    query = state["query"]
    data_file = state.get("data_file", "data/sample_sales.csv")
    steps = state.get("planned_steps", [])

    # 先读取数据获取列名
    columns_info = {"date": "日期", "sales": "销售额", "product": "产品"}
    try:
        df_preview = pd.read_csv(data_file, encoding='gbk', nrows=3)
        cols = df_preview.columns.tolist()
        # 识别各类型列
        date_col = next((c for c in cols if any(k in c for k in ['日期', 'date', '时间', '年月'])), cols[0])
        sales_col = next((c for c in cols if any(k in c for k in ['销售额', 'sales', '利润', 'profit', '金额'])), cols[-1])
        product_col = next((c for c in cols if any(k in c for k in ['产品', 'product', '类别', 'category'])), cols[0])
        columns_info = {"date": date_col, "sales": sales_col, "product": product_col}
    except Exception:
        pass

    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    if not api_key:
        # 使用智能默认代码生成器
        generated_code = _default_code_generator(query, data_file, steps)
        return {**state, "generated_code": generated_code}

    try:
        llm = ChatOpenAI(
            model=os.getenv("MODEL_NAME", "deepseek-chat"),
            api_key=api_key,
            base_url=base_url,
            temperature=0.3,
            max_tokens=2000
        )
        steps_str = "\n".join([f"- {s}" for s in steps])
        prompt = CODE_GENERATOR_PROMPT.format(
            query=query,
            data_file=data_file,
            columns=list(columns_info.values()),
            steps=steps_str,
            date_col=columns_info["date"],
            sales_col=columns_info["sales"],
            product_col=columns_info["product"]
        )
        response = llm.invoke(prompt)
        code = response.content.strip()

        # 清理 markdown 代码块
        if code.startswith("```"):
            lines = code.split("\n")
            code = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

        # 修复 LLM 生成代码的常见问题
        code = _fix_generated_code(code, data_file)

        return {**state, "generated_code": code}

    except Exception as e:
        generated_code = _default_code_generator(query, data_file, steps)
        return {**state, "generated_code": generated_code, "error": "代码生成失败: " + str(e)}


def _fix_generated_code(code: str, data_file: str) -> str:
    """修复 LLM 生成的代码中的常见问题"""
    # 1. 替换 CHART_BASE64: 为 [IMAGE:
    code = code.replace("CHART_BASE64:", "[IMAGE:")
    code = code.replace("CHART_BASE64 :", "[IMAGE:")
    
    # 2. 确保使用 gbk 编码读取中文 CSV
    if "pd.read_csv" in code and "encoding=" not in code:
        # 在第一个 pd.read_csv 后添加 encoding 参数
        import re
        code = re.sub(
            r"pd\.read_csv\(([^)]+)\)",
            r"pd.read_csv(\1, encoding='gbk')",
            code,
            count=1
        )
    
    # 3. 添加 _last_fig 全局变量
    if "_last_fig = fig" not in code and "plt.savefig" in code:
        code = code.replace("plt.close()", "_last_fig = fig\nplt.close()")
    
    # 4. 添加字体配置
    if "plt.rcParams" not in code:
        code = code.replace(
            "import matplotlib.pyplot as plt",
            "import matplotlib.pyplot as plt\nplt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']\nplt.rcParams['axes.unicode_minus'] = False"
        )
    
    return code


def _detect_columns(df: pd.DataFrame, steps: List[str], query: str):
    """
    从实际 DataFrame 中智能识别分组字段、数值字段、日期字段等。
    返回 dict 包含：
        group_col: 实际存在的列名（用于分组）
        value_col: 实际存在的数值列名
        is_date_group: 是否需要从日期列提取月份/年份
        date_col: 日期列名（如果有）
        group_type: "month" / "year" / "quarter" / "raw"
    """
    cols = df.columns.tolist()
    # 归一化列名方便匹配
    col_lower = {c: c for c in cols}  # 原样保留
    col_set = set(c.lower() for c in cols)

    # 解析 steps 中的分组字段
    group_step = next((s for s in steps if s.startswith("group_by:")), None)
    group_desc = group_step.split(":", 1)[1] if group_step else ""

    # 解析 query 中的分组关键词
    query_lower = query.lower()

    # 候选分组列
    group_col = None
    is_date_group = False
    date_col = None
    group_type = "raw"

    # 1. 首先检查是否有日期列
    date_candidates = [c for c in cols if any(kw in c.lower() for kw in ["date", "日期", "time", "年月"])]
    if date_candidates:
        date_col = date_candidates[0]
        # 如果步骤要求按月份/年份分组
        if "月" in group_desc or "month" in group_desc or "月份" in group_desc or "月" in query_lower:
            group_col = date_col
            is_date_group = True
            group_type = "month"
        elif "年" in group_desc or "year" in group_desc or "年份" in group_desc or "年" in query_lower:
            group_col = date_col
            is_date_group = True
            group_type = "year"
        else:
            # 默认按月份分组
            group_col = date_col
            is_date_group = True
            group_type = "month"
    else:
        # 2. 尝试匹配其他分组字段
        for candidate in cols:
            if group_desc and (candidate == group_desc or candidate.lower() == group_desc.lower()):
                group_col = candidate
                break
        if not group_col:
            # 根据 query 猜测
            for kw, possible in [("产品", "产品"), ("product", "产品"), ("类别", "类别")]:
                if kw in query_lower:
                    for c in cols:
                        if c.lower() == possible.lower():
                            group_col = c
                            break
            if not group_col:
                group_col = cols[0]  # 默认第一列

    # 数值列（销售额、利润等）
    value_col = None
    # 从 calculate 步骤中提取描述
    calc_step = next((s for s in steps if s.startswith("calculate:")), None)
    calc_desc = calc_step.split(":", 1)[1] if calc_step else ""
    # 从 query 中寻找数值关键词
    for kw in ["销售额", "sales", "利润", "profit", "销量", "数量"]:
        if kw in calc_desc or kw in query_lower:
            for c in cols:
                if c.lower() == kw.lower() or kw.lower() in c.lower():
                    value_col = c
                    break
            if value_col:
                break
    if not value_col:
        # 取第一个数值列（尝试自动检测）
        for c in cols:
            if df[c].dtype in ['int64', 'float64']:
                value_col = c
                break
        if not value_col:
            value_col = cols[-1]

    return {
        "group_col": group_col,
        "value_col": value_col,
        "is_date_group": is_date_group,
        "date_col": date_col,
        "group_type": group_type,
        "cols": cols
    }


def _default_code_generator(query: str, data_file: str, steps: List[str]) -> str:
    """
    智能默认代码生成器：实际读取数据文件，动态适配列名。
    """
    import re

    # 1. 解析步骤，提取关键信息（初步）
    load_file = data_file if data_file and os.path.exists(data_file) else "data/sample_sales.csv"
    group_by_field = None
    calc_field = None
    calc_agg = "sum"
    chart_type = "bar"
    has_chart = False

    need_clean = False
    need_handle_missing = False
    rename_mapping = {}
    filter_condition = ""
    sort_by = ""
    sort_ascending = True
    need_join = False
    join_file = ""

    for step in steps:
        step_lower = step.lower()
        if step_lower.startswith("load_data:"):
            load_file = step.split(":", 1)[1]
        elif step_lower.startswith("clean_data"):
            need_clean = True
        elif step_lower.startswith("handle_missing"):
            need_handle_missing = True
        elif step_lower.startswith("rename_columns:"):
            spec = step.split(":", 1)[1]
            pairs = spec.split(",")
            for pair in pairs:
                if "->" in pair:
                    old, new = pair.split("->", 1)
                    rename_mapping[old.strip()] = new.strip()
        elif step_lower.startswith("filter_data:"):
            filter_condition = step.split(":", 1)[1]
        elif step_lower.startswith("sort_data:"):
            parts = step.split(":")
            sort_by = parts[1] if len(parts) > 1 else ""
            if len(parts) > 2 and parts[2].lower() == "desc":
                sort_ascending = False
        elif step_lower.startswith("join_data:"):
            need_join = True
            join_file = step.split(":", 1)[1]
        elif step_lower.startswith("group_by:"):
            group_by_field = step.split(":", 1)[1]
        elif step_lower.startswith("calculate:"):
            calc_desc = step.split(":", 1)[1]
            if "平均值" in calc_desc or "均值" in calc_desc:
                calc_agg = "mean"
            elif "求和" in calc_desc:
                calc_agg = "sum"
            elif "计数" in calc_desc:
                calc_agg = "count"
            elif "最大" in calc_desc:
                calc_agg = "max"
            elif "最小" in calc_desc:
                calc_agg = "min"
            calc_field = calc_desc
        elif step_lower.startswith("generate_chart:"):
            has_chart = True
            chart_type_raw = step.split(":", 1)[1]
            # 支持中英文图表类型
            chart_type_map = {
                "bar": "bar", "柱状图": "bar", "条形图": "bar",
                "line": "line", "折线图": "line", "线图": "line",
                "pie": "pie", "饼图": "pie",
                "scatter": "scatter", "散点图": "scatter",
            }
            chart_type = chart_type_map.get(chart_type_raw.lower(), "bar")

    # 2. 读取实际数据文件以获取列信息
    try:
        # 尝试自动检测分隔符和编码（优先 utf-8，失败则尝试 gbk）
        try:
            df_sample = pd.read_csv(load_file, nrows=5, engine='python', sep=None, encoding='utf-8')
        except UnicodeDecodeError:
            df_sample = pd.read_csv(load_file, nrows=5, engine='python', sep=None, encoding='gbk')
        cols_info = _detect_columns(df_sample, steps, query)
    except Exception as e:
        # 如果文件读取失败，使用内置演示数据
        print(f"警告：无法读取数据文件 {load_file}，将使用内置演示数据。错误：{e}")
        df_sample = pd.DataFrame({
            '月份': ['1月', '2月', '3月', '4月', '5月', '6月'],
            '销售额': [1200, 1500, 1300, 1800, 2000, 1750],
            '利润': [200, 280, 220, 350, 400, 320]
        })
        cols_info = _detect_columns(df_sample, steps, query)

    group_col = cols_info["group_col"]
    value_col = cols_info["value_col"]
    date_col = cols_info["date_col"]
    is_date_group = cols_info["is_date_group"]
    group_type = cols_info["group_type"]

    # 3. 构建代码字符串
    code_lines = []
    code_lines.append("import pandas as pd")
    code_lines.append("import numpy as np")
    code_lines.append("import matplotlib")
    code_lines.append("matplotlib.use('Agg')")
    code_lines.append("import matplotlib.pyplot as plt")
    code_lines.append("import seaborn as sns")
    code_lines.append("from io import BytesIO")
    code_lines.append("import base64")
    # 配置中文字体
    code_lines.append("try:")
    code_lines.append("    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']")
    code_lines.append("    plt.rcParams['axes.unicode_minus'] = False")
    code_lines.append("except:")
    code_lines.append("    pass")
    code_lines.append("")
    code_lines.append("# 加载数据")
    # 自动检测分隔符和编码（避免分隔符和编码错误）
    code_lines.append(f"try:")
    code_lines.append(f"    df = pd.read_csv('{load_file}', sep=None, engine='python', encoding='utf-8')")
    code_lines.append(f"except UnicodeDecodeError:")
    code_lines.append(f"    df = pd.read_csv('{load_file}', sep=None, engine='python', encoding='gbk')")
    code_lines.append(f"except:")
    code_lines.append(f"    df = pd.read_csv('{load_file}')")
    code_lines.append("print('数据加载成功，形状:', df.shape)")
    code_lines.append("print('列名:', df.columns.tolist())")
    code_lines.append("print('前5行:'); print(df.head())")
    code_lines.append("")

    # 数据清洗
    if need_clean:
        code_lines.append("# 去重")
        code_lines.append("initial_len = len(df)")
        code_lines.append("df = df.drop_duplicates()")
        code_lines.append(f"print(f'去除了 {{initial_len - len(df)}} 条重复记录')")
        code_lines.append("")
    if need_handle_missing:
        code_lines.append("# 处理缺失值")
        code_lines.append("before = len(df)")
        code_lines.append("df = df.dropna()")
        code_lines.append(f"print(f'删除了 {{before - len(df)}} 行含缺失值的记录')")
        code_lines.append("")
    if rename_mapping:
        code_lines.append("# 重命名列")
        for old, new in rename_mapping.items():
            code_lines.append(f"df = df.rename(columns={{'{old}': '{new}'}})")
        code_lines.append("")
    if need_join:
        code_lines.append(f"df_other = pd.read_csv('{join_file}')")
        code_lines.append("if 'key' in df.columns and 'key' in df_other.columns:")
        code_lines.append("    df = pd.merge(df, df_other, on='key', how='left')")
        code_lines.append("else:")
        code_lines.append("    df = pd.concat([df, df_other], axis=0, ignore_index=True)")
        code_lines.append("print('合并完成，新形状:', df.shape)")
        code_lines.append("")
    if filter_condition:
        code_lines.append(f"df = df.query('{filter_condition}')")
        code_lines.append(f"print('筛选后剩余 {{len(df)}} 行')")
        code_lines.append("")
    if sort_by:
        code_lines.append(f"df = df.sort_values(by='{sort_by}', ascending={sort_ascending})")
        code_lines.append("")

    # 分组聚合部分（重点）
    if group_col and value_col:
        # 如果需要从日期列提取月份
        if is_date_group and date_col:
            # 将日期列转为 datetime
            code_lines.append(f"# 将 {date_col} 列转为 datetime")
            code_lines.append(f"df['{date_col}'] = pd.to_datetime(df['{date_col}'], errors='coerce')")
            if group_type == "month":
                code_lines.append(f"df['_group_key'] = df['{date_col}'].dt.to_period('M').astype(str)")
                group_label = "月份"
            elif group_type == "year":
                code_lines.append(f"df['_group_key'] = df['{date_col}'].dt.year")
                group_label = "年份"
            else:
                code_lines.append(f"df['_group_key'] = df['{date_col}']")
                group_label = date_col
            group_col_actual = "_group_key"
        else:
            group_col_actual = group_col
            group_label = group_col

        code_lines.append("# 分组聚合计算")
        code_lines.append(f"grouped = df.groupby('{group_col_actual}')['{value_col}'].{calc_agg}()")
        code_lines.append(f"print(f'\\n按{group_label}分组，{value_col}的{calc_agg}值：')")
        code_lines.append("print(grouped)")
        code_lines.append("")

        # 生成图表
        if has_chart:
            code_lines.append("# 生成图表")
            code_lines.append("fig, ax = plt.subplots(figsize=(10, 6))")
            if chart_type == "bar":
                code_lines.append(
                    "ax.bar(grouped.index.astype(str), grouped.values, color='steelblue', edgecolor='black')")
            elif chart_type == "line":
                code_lines.append(
                    "ax.plot(grouped.index.astype(str), grouped.values, marker='o', linewidth=2, markersize=8, color='steelblue')")
            elif chart_type == "pie":
                code_lines.append(
                    "ax.pie(grouped.values, labels=grouped.index.astype(str), autopct='%1.1f%%', startangle=90)")
            else:
                code_lines.append("ax.scatter(range(len(grouped)), grouped.values, s=100, alpha=0.6)")
                code_lines.append("ax.set_xticks(range(len(grouped)))")
                code_lines.append("ax.set_xticklabels(grouped.index.astype(str))")
            code_lines.append(f"ax.set_title('{query}')")
            if chart_type != "pie":
                code_lines.append(f"ax.set_xlabel('{group_label}')")
                code_lines.append(f"ax.set_ylabel('{value_col} ({calc_agg})')")
            code_lines.append("plt.xticks(rotation=45)")
            code_lines.append("plt.tight_layout()")
            code_lines.append("")
            code_lines.append("# 保存为 base64")
            code_lines.append("buf = BytesIO()")
            code_lines.append("plt.savefig(buf, format='png')")
            code_lines.append("buf.seek(0)")
            code_lines.append("img_base64 = base64.b64encode(buf.read()).decode('utf-8')")
            code_lines.append("print('[IMAGE:' + img_base64 + ']')")
            code_lines.append("plt.close()")
        else:
            code_lines.append("print('代码执行完成。')")
    else:
        code_lines.append("print('无法执行分组计算：缺少必要的分组或数值列。')")

    return "\n".join(code_lines)