# 基于 LangGraph 的数据分析智能体 (Code Interpreter)

一个能够理解自然语言、自动编写 Python 代码、执行数据分析，并生成图表的 AI 助手。

## 核心功能

- **任务规划与代码生成**：利用 LangGraph 多节点图，实现"意图识别 → 步骤拆解 → 代码生成 → 执行 → 修正"的闭环
- **安全沙箱**：设计受限的 Python 执行环境，限制危险模块与系统调用
- **自我修正能力**：当代码执行报错时，Agent 自动重写代码（最多 3 次迭代）
- **可视化输出**：支持 Matplotlib 图表生成，以 base64 格式内嵌返回

## 技术栈

- **LangGraph**: 状态管理与工作流编排
- **LangChain**: LLM 接口封装
- **Pandas**: 数据处理
- **Matplotlib/Seaborn**: 数据可视化
- **Streamlit**: Web 前端界面
- **Python Sandbox**: 安全的代码执行环境

## 项目结构

```
langgraph-data-analyst/
├── agent/                    # 核心 Agent 逻辑
│   ├── __init__.py
│   ├── state.py             # AgentState 定义
│   ├── graph.py             # LangGraph 图定义
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── router.py        # 意图识别路由
│   │   ├── planner.py       # 任务拆解
│   │   ├── code_generator.py # 代码生成
│   │   ├── executor.py      # 代码执行沙箱
│   │   ├── reflector.py     # 错误修正
│   │   └── formatter.py     # 结果格式化
│   └── tools/
│       ├── __init__.py
│       └── python_sandbox.py # 安全沙箱实现
├── app.py                   # Streamlit 前端
├── main.py                  # CLI 入口
├── data/                    # 示例数据
│   └── sample_sales.csv
├── requirements.txt
└── README.md
```

## 安装

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp  .env
# 编辑 .env 添加你的 API Key
```

## 使用方法

### 方式一：Streamlit 前端

```bash
streamlit run app.py
```

然后在浏览器中访问 http://localhost:8501

### 方式二：命令行

```bash
python main.py "帮我对 sales.csv 计算月均销售额并画柱状图"
```

## 使用示例

### 数据分析任务

```
用户: 帮我分析 sales.csv 数据，计算每月销售额并绘制折线图
```

### 响应流程

1. **路由识别**: 识别为数据分析任务
2. **任务规划**: 拆解为读取数据 → 计算月均 → 生成图表
3. **代码生成**: LLM 生成 Python 代码
4. **安全执行**: 在沙箱中执行代码
5. **错误修正**: 如有错误，自动重写代码（最多3次）
6. **结果输出**: 返回分析结果和可视化图表

## 安全说明

沙箱环境限制：
- 仅允许导入: `pandas`, `numpy`, `matplotlib`, `seaborn`, `io`, `base64`, `json`
- 禁用危险函数: `open`, `eval`, `exec`, `compile`, `import`, `reload`
- 限制文件系统访问
- 代码执行超时: 30 秒

## 许可证

MIT
