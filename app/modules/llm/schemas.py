from dataclasses import dataclass, field


@dataclass
class ChatMessage:
    role: str   # system | user | assistant
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    prompt_version: str = "unknown"
