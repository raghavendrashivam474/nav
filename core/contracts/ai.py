from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AIMessage:
    role: str
    content: str


@dataclass(frozen=True)
class AIRequest:
    messages: list[AIMessage]
    temperature: float = 0.7
    max_tokens: int | None = None
    options: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AIResponse:
    content: str
    model_used: str
    usage: dict[str, int] = field(default_factory=dict)
    raw_response: Any | None = None


class AIGateway(ABC):
    @abstractmethod
    def generate(self, request: AIRequest) -> AIResponse:
        pass

    async def generate_stream(self, request: AIRequest) -> AsyncIterator[str]:
        """Stream tokens asynchronously. Defaults to wrapping generate()."""
        response = self.generate(request)
        if response.content:
            yield response.content
