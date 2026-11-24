"""The seam between the replay harness and a chat model.

In production this is Claude (Haiku 4.5) through the Anthropic SDK, with the
worker's tools and the cached system prompt. Here it is a Protocol, so the
harness runs offline against the fakes in `refusal_guard.fakes`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol, TypedDict


class Message(TypedDict):
    role: Literal["user", "assistant"]
    content: str


@dataclass
class Reply:
    """What the model said back, and the tools it called (by name)."""

    text: str
    tools: list[str] = field(default_factory=list)

    @property
    def ended(self) -> bool:
        return "end_call" in self.tools


class ChatModel(Protocol):
    def reply(self, system: str, messages: Sequence[Message]) -> Reply:
        """One model turn: the agent's next words for this conversation."""
        ...
