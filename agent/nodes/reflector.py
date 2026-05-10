"""
错误修正节点
"""
import os
from ..state import DataAnalysisState


# 错误修正提示词
REFLECTOR_PROMPT = """你是一个代码修正专家。分析执行错误并生成修正后的代码。

## 原始代码
```python
{original_code}
```

## 执行错误
```
{error}
```

## 用户需求
{query}

## 修正要求
1. 分析错误原因
2. 生成修正后的代码
3. 确保代码安全可执行
4. 只返回代码，不要有任何解释

请生成修正后的代码："""


def reflector_node(state: DataAnalysisState) -> DataAnalysisState:
    """
    错误修正节点：当代码执行失败时，读取错误信息并修正代码
    
    Args:
        state: 当前状态，包含 error, generated_code, retry_count
    
    Returns:
        更新后的状态，包含修正后的 generated_code 和 increased retry_count
    """
    from langchain_openai import ChatOpenAI
    
    error = state.get("error", "")
    original_code = state.get("generated_code", "")
    query = state.get("query", "")
    retry_count = state.get("retry_count", 0)
    
    # 获取 LLM
    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

    
    if not api_key or not original_code:
        # 无法修正，返回原状态
        return {
            **state,
            "retry_count": retry_count + 1,
            "error": f"无法修正代码 (已达到重试次数上限)"
        }
    
    try:
        llm = ChatOpenAI(
            model=os.getenv("MODEL_NAME", "deepseek-chat"),
            api_key=api_key,
            base_url=base_url,
            temperature=0.3,
            max_tokens=2000
        )
        
        # 构建提示词
        prompt = REFLECTOR_PROMPT.format(
            original_code=original_code,
            error=error,
            query=query
        )
        
        # 调用 LLM
        response = llm.invoke(prompt)
        fixed_code = response.content.strip()
        
        # 清理代码
        if fixed_code.startswith("```"):
            lines = fixed_code.split("\n")
            fixed_code = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        return {
            **state,
            "generated_code": fixed_code,
            "retry_count": retry_count + 1,
            "error": ""  # 清除之前的错误
        }
        
    except Exception as e:
        return {
            **state,
            "retry_count": retry_count + 1,
            "error": f"修正失败: {str(e)}"
        }
