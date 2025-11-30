# Programmatic Tool Calling

基于 [Anthropic Advanced Tool Use](https://www.anthropic.com/engineering/advanced-tool-use) 文章实现的代码编排式工具调用 Demo。

## 核心思想

传统的 Function Calling 是**逐个调用**工具，每次调用都需要一轮模型推理。Programmatic Tool Calling 则让模型**生成代码**来编排多个工具调用，一次推理完成复杂逻辑。

```
传统方式（3 次推理）：
  轮次1: 调用 get_customer_orders("customer_001")
  轮次2: 调用 get_customer_orders("customer_002")  
  轮次3: 汇总结果

Programmatic 方式（1 次推理）：
  for cid in ["customer_001", "customer_002"]:
      orders = call_tool("get_customer_orders", customer_id=cid)
      # 在代码中直接处理...
```

## 项目结构

```
programmatic_tool_calling/
├── main.py          # 主程序，ProgrammaticToolAgent 实现
├── llm.py           # LLM 客户端抽象层（支持 OpenAI/Anthropic）
├── data_model.py    # 数据模型定义
├── tools.py         # 工具函数实现
├── mock_db.py       # 模拟数据库
└── README.md
```

## 快速开始

```bash
# 安装依赖
pip install openai anthropic

# 运行
python main.py
```

## 设计要点

### 1. 统一的返回格式

所有工具返回统一格式，便于模型理解和处理：

```python
{
    "success": bool,   # 是否成功
    "msg": str,        # 状态信息
    "data": any        # 业务数据
}
```

### 2. 工具描述中包含返回格式

如果工具需要被 `execute_python_code` 编排调用，其 `description` 必须包含返回格式说明：

```python
ToolDefinition(
    name="get_customer_orders",
    description="""获取指定客户的所有订单。
返回: {success: bool, msg: str, data: [{"id": str, "total": float, ...}]}""",
    ...
)
```

**为什么放在 description 而不是 system prompt？**
- 工具定义已经暴露给模型，信息更内聚
- 避免重复，单一信息源
- 新增工具时自动生效

### 3. 安全的代码执行环境

`execute_python_code` 在受限环境中执行代码：

```python
safe_globals = {
    "__builtins__": {
        # 只允许安全的内置函数
        "print", "len", "range", "sum", "min", "max", "sorted",
        "list", "dict", "str", "int", "float", "bool", ...
    },
    "call_tool": call_tool,  # 注入工具调用函数
    "json": json,
    "math": math,
}
```

**安全限制：**
- 禁用危险模块：`os`, `sys`, `subprocess`, `__import__` 等
- 只能调用已注册且 `allow_code_execution=True` 的工具
- 输出通过 `stdout`/`stderr` 捕获

### 4. LLM 客户端抽象

支持多种模型后端：

```python
# OpenAI
client = OpenAIClient(model="gpt-4o")

# Anthropic Claude
client = AnthropicClient(model="claude-sonnet-4-20250514")

# DeepSeek（OpenAI 兼容）
client = OpenAIClient(
    api_key="your-key",
    base_url="https://api.deepseek.com",
    model="deepseek-chat"
)
```

## System Prompt 策略

引导模型选择合适的调用方式：

| 场景 | 方式 | 示例 |
|------|------|------|
| 纯查询，无后续处理 | 直接调用工具 | "customer_001 有哪些订单？" |
| 需要计算/分析 | execute_python_code | "计算订单总额" |
| 遍历多个对象 | execute_python_code | "分析所有客户" |
| 组合多个工具 | execute_python_code | "查询并计算折扣" |

**关键原则：** 复杂任务应在一次 `execute_python_code` 中完成全部逻辑（包括数据获取），不要先调用工具再写代码。

## 示例

### 查询 + 计算（应使用代码完成）

用户：*"如果给 customer_001 的订单 10% 折扣，能节省多少？"*

```python
# execute_python_code 生成的代码
result = call_tool("get_customer_orders", customer_id="customer_001")
if result["success"]:
    total = sum(order["total"] for order in result["data"])
    savings = total * 0.1
    print(f"总金额: {total:.2f}元")
    print(f"节省: {savings:.2f}元")
```

### 遍历分析（应使用代码完成）

用户：*"分析所有客户的消费情况，找出消费最高的"*

```python
# execute_python_code 生成的代码
customers = call_tool("list_all_customers")
results = []
for cid in customers["data"]:
    orders = call_tool("get_customer_orders", customer_id=cid)
    if orders["success"]:
        total = sum(o["total"] for o in orders["data"])
        results.append({"customer": cid, "total": total})

top = max(results, key=lambda x: x["total"])
print(f"消费最高: {top['customer']}，金额: {top['total']:.2f}元")
```

## 优势

| 对比项 | 传统 Tool Calling | Programmatic Tool Calling |
|--------|------------------|--------------------------|
| 推理次数 | 每个工具调用一次 | 一次生成所有逻辑 |
| 上下文消耗 | 多轮对话累积 | 代码更紧凑 |
| 复杂编排 | 困难 | 原生支持循环、条件 |
| 调试 | 分散在多轮 | 代码集中，易追踪 |

## 参考

- [Anthropic: Advanced Tool Use](https://www.anthropic.com/engineering/advanced-tool-use)
- [Anthropic: Claude Code Sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)
