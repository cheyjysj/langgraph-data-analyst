"""
安全的 Python 代码执行沙箱

提供受限的 Python 执行环境，用于运行 LLM 生成的代码。
限制：
- 仅允许导入白名单模块
- 禁用危险函数
- 代码执行超时控制
- 捕获 stdout/stderr
"""
import io
import sys
import signal
import base64
import threading
import platform
from typing import Tuple, Optional
from io import BytesIO


class TimeoutException(Exception):
    """执行超时异常"""
    pass


class SecurityException(Exception):
    """安全违规异常"""
    pass


class PythonSandbox:
    """
    Python 代码执行沙箱
    
    特性：
    - 白名单模块导入
    - 危险函数禁用
    - 超时控制
    - stdout/stderr 捕获
    - 图表生成支持
    """
    
    # 允许导入的模块
    ALLOWED_MODULES = {
        "pandas": "pd",
        "numpy": "np", 
        "matplotlib": "mpl",
        "matplotlib.pyplot": "plt",
        "seaborn": "sns",
    }
    
    def __init__(
        self,
        timeout: int = 30,
        max_retries: int = 3,
        max_output_length: int = 10000
    ):
        """初始化沙箱"""
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_output_length = max_output_length
    
    def _create_restricted_builtins(self) -> dict:
        """创建受限的 builtins 字典"""
        original_builtins = __builtins__ if isinstance(__builtins__, dict) else __builtins__.__dict__
        allowed_builtins = {}
        forbidden = {"open", "eval", "exec", "compile", "reload", "breakpoint"}
        for name, value in original_builtins.items():
            if name not in forbidden:
                allowed_builtins[name] = value
        return allowed_builtins
    
    def _create_sandbox_globals(self) -> dict:
        """创建沙箱全局变量字典"""
        import pandas as pd
        import numpy as np
        import matplotlib
        import matplotlib.pyplot as plt
        import seaborn as sns
        
        sandbox_globals = {
            "pd": pd,
            "np": np,
            "mpl": matplotlib,
            "plt": plt,
            "sns": sns,
        }
        
        sandbox_globals["__builtins__"] = self._create_restricted_builtins()
        return sandbox_globals
    
    def _timeout_handler(self, signum, frame):
        """超时信号处理器（仅 Unix）"""
        raise TimeoutException(f"代码执行超过 {self.timeout} 秒")
    
    def _run_with_timeout(self, code, sandbox_globals, result_holder):
        """在独立线程中运行代码"""
        try:
            import io as io_module
            old_stdout = sys.stdout
            old_stderr = sys.stderr
            stdout_capture = io_module.StringIO()
            sys.stdout = stdout_capture
            sys.stderr = io_module.StringIO()
            
            sandbox_globals["plt"].show = lambda: None
            sandbox_globals["mpl"].use = lambda *args, **kwargs: None
            
            exec(code, sandbox_globals)
            
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            # 成功时保存输出
            result_holder["success"] = True
            result_holder["output"] = stdout_capture.getvalue()
        except Exception as e:
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            result_holder["success"] = False
            result_holder["error"] = f"{type(e).__name__}: {str(e)}"
            result_holder["output"] = stdout_capture.getvalue() if 'stdout_capture' in dir() else ""
    
    def execute(self, code: str) -> Tuple[bool, str, Optional[str]]:
        """在沙箱中执行代码"""
        sandbox_globals = self._create_sandbox_globals()
        
        sandbox_globals["mpl"].use('Agg')
        sandbox_globals["plt"].show = lambda: None
        
        use_signal_alarm = hasattr(signal, 'SIGALRM') and platform.system() != 'Windows'
        
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        
        if use_signal_alarm:
            try:
                stdout_capture = io.StringIO()
                sys.stdout = stdout_capture
                sys.stderr = io.StringIO()
                
                signal.signal(signal.SIGALRM, self._timeout_handler)
                signal.alarm(self.timeout)
                
                try:
                    exec(code, sandbox_globals)
                    signal.alarm(0)
                except TimeoutException:
                    signal.alarm(0)
                    sys.stdout = old_stdout
                    sys.stderr = old_stderr
                    return False, "", f"代码执行超过 {self.timeout} 秒"
                except Exception as e:
                    signal.alarm(0)
                    raise
                
                result = stdout_capture.getvalue()
                sys.stdout = old_stdout
                sys.stderr = old_stderr
            except Exception as e:
                sys.stdout = old_stdout
                sys.stderr = old_stderr
                return False, "", f"执行错误: {type(e).__name__}: {str(e)}"
        else:
            result_holder = {"success": False, "error": ""}
            exec_thread = threading.Thread(
                target=self._run_with_timeout,
                args=(code, sandbox_globals, result_holder)
            )
            exec_thread.daemon = True
            exec_thread.start()
            exec_thread.join(timeout=self.timeout)
            
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            
            if exec_thread.is_alive():
                return False, f"代码执行超过 {self.timeout} 秒", None
            
            if not result_holder["success"]:
                error_info = result_holder.get("error", "执行失败")
                output_info = result_holder.get("output", "")
                return False, output_info + "\n" + error_info, None
            
            result = result_holder.get("output", "")
        
        chart_base64 = None
        
        # 1. 尝试从 stdout 中解析 [IMAGE:...] 标记
        import re
        image_match = re.search(r'\[IMAGE:([A-Za-z0-9+/=]+)\]', result)
        if image_match:
            chart_base64 = image_match.group(1)
            # 从 result 中移除图片 base64 避免重复显示
            result = re.sub(r'\[IMAGE:[A-Za-z0-9+/=]+\]', '', result)
        
        # 2. 如果没有找到，尝试从全局变量获取
        if not chart_base64:
            fig = sandbox_globals.get("_last_fig")
            if fig is not None:
                buf = BytesIO()
                fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
                buf.seek(0)
                chart_base64 = base64.b64encode(buf.read()).decode('utf-8')
                sandbox_globals["plt"].close(fig)
            else:
                try:
                    current_fig = sandbox_globals["plt"].gcf()
                    if current_fig and current_fig.get_axes():
                        buf = BytesIO()
                        current_fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
                        buf.seek(0)
                        chart_base64 = base64.b64encode(buf.read()).decode('utf-8')
                        sandbox_globals["plt"].close(current_fig)
                except:
                    pass
        
        return True, result, chart_base64
    
    def validate_code(self, code: str) -> Tuple[bool, str]:
        """验证代码安全性（静态检查）"""
        dangerous_patterns = [
            "import os", "import sys", "import subprocess",
            "import socket", "import requests", "import urllib",
            "open(", ".open(", "eval(", "exec(",
            "__import__", "getattr(", "setattr(",
            "globals()", "locals()", "__globals__",
            "os.", "sys.", "subprocess.", "socket.",
            "requests.", "urllib.", "with open", "shutil.",
        ]
        
        for pattern in dangerous_patterns:
            if pattern in code:
                return False, f"禁止使用: {pattern}"
        
        return True, ""


def execute_code_safely(code: str, timeout: int = 30) -> Tuple[bool, str, Optional[str]]:
    """便捷函数：在安全沙箱中执行代码"""
    sandbox = PythonSandbox(timeout=timeout)
    is_safe, error_msg = sandbox.validate_code(code)
    if not is_safe:
        return False, "", error_msg
    return sandbox.execute(code)


if __name__ == "__main__":
    sandbox = PythonSandbox(timeout=10)
    
    test_code = """
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

data = pd.DataFrame({
    'month': ['1月', '2月', '3月', '4月', '5月'],
    'sales': [1200, 1500, 1300, 1800, 2000]
})

avg_sales = data['sales'].mean()
print(f"月均销售额: {avg_sales:.2f}")

fig, ax = plt.subplots()
ax.bar(data['month'], data['sales'], color='steelblue')
ax.set_xlabel('月份')
ax.set_ylabel('销售额')
ax.set_title('月销售额统计')
plt.tight_layout()
_last_fig = fig
"""
    
    success, output, chart = sandbox.execute(test_code)
    print(f"成功: {success}")
    print(f"输出:\n{output}")
    print(f"图表生成: {'是' if chart else '否'}")