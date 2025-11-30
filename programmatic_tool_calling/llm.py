from abc import ABC, abstractmethod
from data_model import Message, ToolDefinition, ToolCall
import json
import os

# ============================================================
# LLM 客户端抽象层
# ============================================================

class LLMClient(ABC):
    """LLM 客户端抽象基类"""
    
    @abstractmethod
    def chat(self, messages: list[Message], tools: list[ToolDefinition], system: str = None) -> Message:
        """发送聊天请求"""
        pass
    
    @abstractmethod
    def get_provider_name(self) -> str:
        """获取提供商名称"""
        pass


class OpenAIClient(LLMClient):
    """OpenAI 兼容客户端（支持 OpenAI、DeepSeek、通义千问等）"""
    
    def __init__(self, api_key: str = None, base_url: str = None, model: str = "gpt-4o"):
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError("请安装 openai: pip install openai")
        
        self.model = model
        self.client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url,
        )
    
    def get_provider_name(self) -> str:
        return f"OpenAI Compatible ({self.model})"
    
    def _convert_tools(self, tools: list[ToolDefinition]) -> list[dict]:
        """转换工具定义为 OpenAI 格式"""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                }
            }
            for tool in tools
        ]
    
    def _convert_messages(self, messages: list[Message]) -> list[dict]:
        """转换消息为 OpenAI 格式"""
        result = []
        for msg in messages:
            if msg.role == "tool":
                result.append({
                    "role": "tool",
                    "tool_call_id": msg.tool_call_id,
                    "content": msg.content,
                })
            elif msg.tool_calls:
                result.append({
                    "role": "assistant",
                    "content": msg.content or None,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                            }
                        }
                        for tc in msg.tool_calls
                    ]
                })
            else:
                result.append({
                    "role": msg.role,
                    "content": msg.content,
                })
        return result
    
    def chat(self, messages: list[Message], tools: list[ToolDefinition], system: str = None) -> Message:
        """发送聊天请求"""
        openai_messages = []
        if system:
            openai_messages.append({"role": "system", "content": system})
        openai_messages.extend(self._convert_messages(messages))
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=openai_messages,
            tools=self._convert_tools(tools) if tools else None,
        )
        
        choice = response.choices[0]
        msg = choice.message
        
        tool_calls = []
        if msg.tool_calls:
            for tc in msg.tool_calls:
                tool_calls.append(ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=json.loads(tc.function.arguments),
                ))
        
        return Message(
            role="assistant",
            content=msg.content or "",
            tool_calls=tool_calls,
        )


class AnthropicClient(LLMClient):
    """Anthropic Claude 客户端"""
    
    def __init__(self, api_key: str = None, model: str = "claude-sonnet-4-20250514"):
        try:
            import anthropic
        except ImportError:
            raise ImportError("请安装 anthropic: pip install anthropic")
        
        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key or os.getenv("ANTHROPIC_API_KEY"))
    
    def get_provider_name(self) -> str:
        return f"Anthropic ({self.model})"
    
    def _convert_tools(self, tools: list[ToolDefinition]) -> list[dict]:
        """转换工具定义为 Anthropic 格式"""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.parameters,
            }
            for tool in tools
        ]
    
    def _convert_messages(self, messages: list[Message]) -> list[dict]:
        """转换消息为 Anthropic 格式"""
        result = []
        i = 0
        while i < len(messages):
            msg = messages[i]
            
            if msg.role == "user":
                result.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                if msg.tool_calls:
                    content = []
                    if msg.content:
                        content.append({"type": "text", "text": msg.content})
                    for tc in msg.tool_calls:
                        content.append({
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.arguments,
                        })
                    result.append({"role": "assistant", "content": content})
                else:
                    result.append({"role": "assistant", "content": msg.content})
            elif msg.role == "tool":
                # Anthropic 需要将 tool results 放在 user 消息中
                tool_results = [{"type": "tool_result", "tool_use_id": msg.tool_call_id, "content": msg.content}]
                # 检查后续是否还有连续的 tool 消息
                while i + 1 < len(messages) and messages[i + 1].role == "tool":
                    i += 1
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": messages[i].tool_call_id,
                        "content": messages[i].content,
                    })
                result.append({"role": "user", "content": tool_results})
            
            i += 1
        
        return result
    
    def chat(self, messages: list[Message], tools: list[ToolDefinition], system: str = None) -> Message:
        """发送聊天请求"""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system or "",
            tools=self._convert_tools(tools) if tools else [],
            messages=self._convert_messages(messages),
        )
        
        text_content = ""
        tool_calls = []
        
        for block in response.content:
            if block.type == "text":
                text_content += block.text
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.id,
                    name=block.name,
                    arguments=block.input,
                ))
        
        return Message(
            role="assistant",
            content=text_content,
            tool_calls=tool_calls,
        )