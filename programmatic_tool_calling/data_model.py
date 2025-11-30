from dataclasses import dataclass, field
from typing import Any, Callable


# ============================================================
# 数据模型定义
# ============================================================

@dataclass
class ToolDefinition:
    """工具定义"""
    name: str
    description: str
    parameters: dict
    handler: Callable[..., Any]
    # 允许被代码执行环境调用
    allow_code_execution: bool = True


@dataclass
class ToolCall:
    """工具调用"""
    id: str
    name: str
    arguments: dict


@dataclass
class Message:
    """消息"""
    role: str  # "user", "assistant", "system", "tool"
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None
