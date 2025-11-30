"""
Programmatic Tool Calling Demo
基于 Anthropic 的 Advanced Tool Use 文章实现
https://www.anthropic.com/engineering/advanced-tool-use

功能说明：
- Programmatic Tool Calling 允许 AI 在代码执行环境中调用工具
- 支持多种 LLM 后端（OpenAI、Anthropic、兼容 OpenAI API 的模型）
- 相比传统的自然语言工具调用，可以减少推理次数和上下文消耗
- 适合需要循环、条件判断、数据转换等编排逻辑的场景
"""
import os
import json
from typing import Any
from llm import LLMClient, OpenAIClient
from data_model import Message, ToolDefinition
from tools import get_customer_orders, get_product_info, calculate_discount, list_all_customers


# ============================================================
# Programmatic Tool Calling 代理
# ============================================================

class ProgrammaticToolAgent:
    """
    Programmatic Tool Calling 代理
    
    核心思想：
    1. 定义一个特殊的 "execute_code" 工具，允许 AI 生成并执行代码
    2. 在代码执行环境中，AI 可以调用其他工具
    3. 这样可以实现复杂的编排逻辑（循环、条件、数据转换）
    """
    
    def __init__(self, client: LLMClient):
        self.client = client
        self.tools: dict[str, ToolDefinition] = {}
        # 注意：execute_python_code 的 description 会在 run() 时动态生成
        self._code_execution_tool_registered = False
    
    def _build_code_execution_description(self) -> str:
        """
        动态生成 execute_python_code 的 description
        只列出工具名称（完整定义模型已经看到了）
        """
        # 只获取工具名称列表
        tool_names = [name for name, tool in self.tools.items() if tool.allow_code_execution]
        tools_list = ", ".join(tool_names) if tool_names else "无"
        
        return f"""执行 Python 代码，通过 call_tool() 调用其他工具。

## 工具调用
call_tool(name, **kwargs) → {{success: bool, msg: str, data: any}}
可用工具: {tools_list}

## 可用环境
内置函数: print, len, range, sum, min, max, sorted, list, dict, str, int, float, bool, enumerate, zip, map, filter, round, abs, isinstance, type
模块: json, math

## 注意事项
- 使用 print() 输出结果，stdout 会被捕获返回
- 调用 call_tool 后检查 result["success"] 判断是否成功
- 数据在 result["data"] 中

## 返回格式
{{success: bool, msg: str, data: {{stdout: str, stderr: str}}}}"""
    
    def _register_code_execution_tool(self):
        """注册代码执行工具（description 动态生成）"""
        self.tools["execute_python_code"] = ToolDefinition(
            name="execute_python_code",
            description=self._build_code_execution_description(),
            parameters={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要执行的 Python 代码"
                    }
                },
                "required": ["code"]
            },
            handler=self._execute_code,
            allow_code_execution=False,  # 代码执行工具本身不能在代码中调用
        )
        self._code_execution_tool_registered = True
    
    def register_tool(self, tool: ToolDefinition):
        """注册工具"""
        self.tools[tool.name] = tool
    
    def _execute_code(self, code: str) -> dict:
        """
        执行 Python 代码
        
        这是 Programmatic Tool Calling 的核心：
        - 创建一个安全的执行环境
        - 注入 call_tool 函数，让代码可以调用其他工具
        - 捕获输出和返回值
        """
        import io
        from contextlib import redirect_stdout, redirect_stderr
        
        # 记录所有工具调用
        tool_calls_log = []
        
        # 创建工具调用函数
        def call_tool(tool_name: str, **kwargs) -> Any:
            """在代码中调用工具"""
            if tool_name not in self.tools:
                result = {"success": False, "msg": f"Unknown tool: {tool_name}", "data": None}
                tool_calls_log.append({"tool": tool_name, "args": kwargs, "result": result})
                return result
            
            tool = self.tools[tool_name]
            if not tool.allow_code_execution:
                result = {"success": False, "msg": f"Tool {tool_name} cannot be called from code", "data": None}
                tool_calls_log.append({"tool": tool_name, "args": kwargs, "result": result})
                return result
            
            try:
                result = tool.handler(**kwargs)
            except Exception as e:
                result = {"success": False, "msg": str(e), "data": None}
            
            # 记录工具调用和结果
            tool_calls_log.append({
                "tool": tool_name,
                "args": kwargs,
                "result": result,
            })
            return result
        
        # 创建安全的执行环境
        safe_globals = {
            "__builtins__": {
                "print": print,
                "len": len,
                "range": range,
                "enumerate": enumerate,
                "zip": zip,
                "map": map,
                "filter": filter,
                "sorted": sorted,
                "sum": sum,
                "min": min,
                "max": max,
                "abs": abs,
                "round": round,
                "list": list,
                "dict": dict,
                "set": set,
                "tuple": tuple,
                "str": str,
                "int": int,
                "float": float,
                "bool": bool,
                "True": True,
                "False": False,
                "None": None,
                "isinstance": isinstance,
                "type": type,
            },
            "call_tool": call_tool,
            "json": __import__("json"),
            "math": __import__("math"),
        }
        
        # 捕获输出
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        
        try:
            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                exec(code, safe_globals)
            
            stdout_output = stdout_capture.getvalue()
            stderr_output = stderr_capture.getvalue()
            
            res = {
                "success": True,
                "msg": "ok",
                "data": {
                    "stdout": stdout_output,
                    "stderr": stderr_output,
                }
            }
        except Exception as e:
            res = {
                "success": False,
                "msg": str(e),
                "data": {
                    "stdout": stdout_capture.getvalue(),
                    "stderr": stderr_capture.getvalue(),
                }
            }
        print("tool_calls_log: ", tool_calls_log)
        return res
    
    def run(self, user_query: str, system_prompt: str = None) -> str:
        """
        运行代理
        
        Args:
            user_query: 用户查询
            system_prompt: 系统提示（可选）
        
        Returns:
            最终回复
        """
        # 动态注册/更新 execute_python_code 工具（确保 description 包含最新的工具列表）
        self._register_code_execution_tool()
        
        # System prompt：引导模型根据任务复杂度选择合适的方式
        default_system = """你是一个智能助手，可以使用工具来完成任务。

## 工具使用策略

### 直接调用工具
仅当任务是**纯查询且无需后续处理**时使用。
例如："customer_001 有哪些订单？" → get_customer_orders

### 使用 execute_python_code
当任务涉及以下情况时，必须使用代码完成**全部逻辑**（包括数据获取）：
- 对查询结果进行计算、统计、排序
- 遍历多个对象
- 组合多个工具的结果
- 任何需要"先查后算"的场景

重要：不要先调用工具获取数据，再写代码处理。应该在代码中用 call_tool 完成全部流程。

请用中文回复用户。"""
        
        system = system_prompt or default_system
        messages = [Message(role="user", content=user_query)]
        
        print(f"\n{'='*60}")
        print(f"使用模型: {self.client.get_provider_name()}")
        print(f"{'='*60}")
        print(f"\n📝 用户查询: {user_query}\n")
        
        # 获取所有工具（用于 API 调用）
        all_tools = list(self.tools.values())
        
        # 对话循环
        max_iterations = 10
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            print(f"\n--- 迭代 {iteration} ---")
            
            # 调用 LLM
            response = self.client.chat(messages, all_tools, system)
            
            # 如果没有工具调用，返回最终回复
            if not response.tool_calls:
                print(f"\n✅ 最终回复:")
                print(response.content)
                return response.content
            
            # 处理工具调用
            messages.append(response)
            
            for tool_call in response.tool_calls:
                print(f"\n🔧 调用工具: {tool_call.name}")
                print(f"   参数: {json.dumps(tool_call.arguments, ensure_ascii=False, indent=2)}")
                
                # 执行工具
                if tool_call.name in self.tools:
                    tool = self.tools[tool_call.name]
                    try:
                        result = tool.handler(**tool_call.arguments)
                    except Exception as e:
                        result = {"error": str(e)}
                else:
                    result = {"error": f"Unknown tool: {tool_call.name}"}
                
                result_str = json.dumps(result, ensure_ascii=False, indent=2)
                print(f"   结果: {result_str[:500]}{'...' if len(result_str) > 500 else ''}")
                
                # 添加工具结果
                messages.append(Message(
                    role="tool",
                    content=result_str,
                    tool_call_id=tool_call.id,
                    name=tool_call.name,
                ))
        
        return "达到最大迭代次数"


# ============================================================
# 主程序
# ============================================================

def create_demo_tools() -> list[ToolDefinition]:
    """创建演示工具"""
    return [
        ToolDefinition(
            name="get_customer_orders",
            description="""获取指定客户的所有订单。
返回格式: {success: bool, msg: str, data: [{"id": str, "total": float, "status": str, "items": list}]}""",
            parameters={
                "type": "object",
                "properties": {
                    "customer_id": {
                        "type": "string",
                        "description": "客户ID，格式为 customer_XXX"
                    }
                },
                "required": ["customer_id"]
            },
            handler=get_customer_orders,
        ),
        ToolDefinition(
            name="get_product_info",
            description="""获取产品详细信息。
返回格式: {success: bool, msg: str, data: {"name": str, "price": float, "stock": int}}""",
            parameters={
                "type": "object",
                "properties": {
                    "sku": {
                        "type": "string",
                        "description": "产品SKU编码"
                    }
                },
                "required": ["sku"]
            },
            handler=get_product_info,
        ),
        ToolDefinition(
            name="calculate_discount",
            description="""计算折扣后的价格。
返回格式: {success: bool, msg: str, data: {"original": float, "discount_percent": float, "final_price": float}}""",
            parameters={
                "type": "object",
                "properties": {
                    "total": {
                        "type": "number",
                        "description": "原始价格"
                    },
                    "discount_percent": {
                        "type": "number",
                        "description": "折扣百分比（0-100）"
                    }
                },
                "required": ["total", "discount_percent"]
            },
            handler=calculate_discount,
        ),
        ToolDefinition(
            name="list_all_customers",
            description="""列出系统中所有的客户ID。
返回格式: {success: bool, msg: str, data: ["customer_001", "customer_002", ...]}""",
            parameters={
                "type": "object",
                "properties": {},
            },
            handler=list_all_customers,
        ),
    ]


def main():
    """主函数"""
    print("\n" + "🚀" * 20)
    print("\nProgrammatic Tool Calling 演示")
    print("\n这个演示展示了如何让 AI 使用代码来编排多个工具调用。")
    print("相比传统的逐个工具调用，这种方式可以：")
    print("  1. 减少推理次数（一次生成所有逻辑）")
    print("  2. 节省上下文窗口（代码比多轮对话更紧凑）")
    print("  3. 支持复杂的编排逻辑（循环、条件、数据转换）")
    print("\n" + "🚀" * 20)
    
    client = OpenAIClient(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com",
        model="deepseek-chat"
    )
    
    # 创建代理
    agent = ProgrammaticToolAgent(client)
    
    # 注册工具
    for tool in create_demo_tools():
        agent.register_tool(tool)
    
    # 运行查询
    queries = [
        "帮我查询 customer_001 的所有订单",
        "请分析所有客户的订单情况，计算每个客户的订单总金额，并找出消费最高的客户。",
        "如果给予 customer_001 的所有订单 10% 折扣，总共能节省多少钱。",
        "帮我查询 customer_001 的所有订单，并计算如果给予 10% 折扣，总共能节省多少钱。",
    ]
    
    for query in queries:
        agent.run(query)
        print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    main()
