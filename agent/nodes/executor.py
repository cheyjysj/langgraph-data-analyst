"""
代码执行节点
"""
import os
from typing import Optional
from ..state import DataAnalysisState
from ..tools.python_sandbox import PythonSandbox


def executor_node(state: DataAnalysisState) -> DataAnalysisState:
    """
    代码执行节点：在沙箱中安全执行生成的代码
    
    Args:
        state: 当前状态，包含 generated_code
    
    Returns:
        更新后的状态，包含 execution_output, chart_image, error, execution_success
    """
    code = state.get("generated_code", "")
    
    if not code:
        return {
            **state,
            "error": "没有可执行的代码",
            "execution_success": False,
            "execution_output": ""
        }
    
    # 获取超时设置
    timeout = int(os.getenv("EXECUTION_TIMEOUT", "30"))
    
    # 创建沙箱
    sandbox = PythonSandbox(timeout=timeout)
    
    # 静态验证代码
    is_safe, error_msg = sandbox.validate_code(code)
    if not is_safe:
        return {
            **state,
            "error": f"代码安全检查失败: {error_msg}",
            "execution_success": False,
            "execution_output": ""
        }
    
    # 执行代码
    success, output, chart_base64 = sandbox.execute(code)

    if success:
        return {
            **state,
            "execution_success": True,
            "execution_output": output or "代码执行成功（无输出）",
            "chart_image": chart_base64 or "",
            "error": ""
        }
    else:
        # 重试计数
        retry_count = state.get("retry_count", 0)
        max_retries = state.get("max_retries", 3)

        # 如果重试次数即将耗尽，打印详细调试信息
        if retry_count + 1 >= max_retries:
            real_error = error_msg or output
            print("\n" + "=" * 50)
            print("❌【沙箱执行报错详情】:")
            print(real_error)
            print("\n📝【生成的代码】:")
            print(code)
            print("=" * 50 + "\n")
            # 把报错信息拼接到 output 里
            output = f"{output}\n\n[调试信息] 真实报错:\n{real_error}"

        return {
            **state,
            "execution_success": False,
            "execution_output": output,
            "chart_image": "",
            "error": error_msg or output,
            "retry_count": retry_count + 1  # 确保重试计数正常增加
        }
    



def should_retry(state: DataAnalysisState) -> str:
    """
    判断是否需要重试
    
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
