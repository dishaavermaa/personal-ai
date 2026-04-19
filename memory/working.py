"""
memory/working.py
-----------------
Working memory: manages the current context window state.

This is one of the hardest engineering problems in this project:
You cannot fit a person's entire information environment into one prompt.
This module builds a smart compressed context from available data.
"""

import json
from dataclasses import dataclass
from typing import Optional
from loguru import logger

try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False


@dataclass
class ContextItem:
    type: str
    content: str
    priority: int    # 1 = most important
    tokens: int
    summary: Optional[str] = None


class WorkingMemory:
    """
    Manages the context window for the reasoning loop.
    
    Key decisions:
    - What to include in full
    - What to summarise
    - What to discard
    - How to compress without losing signal
    
    Budget: ~8000 tokens for working memory context
    (leaves room for tool calls + response generation)
    """

    def __init__(self, max_tokens: int = 8000):
        self.max_tokens = max_tokens
        self.items: list[ContextItem] = []
        
        if TIKTOKEN_AVAILABLE:
            self.encoder = tiktoken.encoding_for_model("gpt-4")
        else:
            self.encoder = None

    def count_tokens(self, text: str) -> int:
        """Estimate token count."""
        if self.encoder:
            return len(self.encoder.encode(text))
        # Rough estimate: 1 token ≈ 4 chars
        return len(text) // 4

    def add(self, type: str, content: str, priority: int = 3, summary: str = None):
        """Add an item to working memory."""
        tokens = self.count_tokens(content)
        item = ContextItem(
            type=type,
            content=content,
            priority=priority,
            tokens=tokens,
            summary=summary
        )
        self.items.append(item)
        self._trim_if_needed()

    def build_context(self, memory_results: list[dict]) -> str:
        """
        Build a compressed context string from memory results.
        Smart compression: include full content for high-priority items,
        summaries for lower priority, discard if over budget.
        """
        if not memory_results:
            return ""

        # Sort by relevance
        sorted_results = sorted(
            memory_results,
            key=lambda x: x.get("relevance", 0),
            reverse=True
        )
        
        context_parts = []
        total_tokens = 0
        budget = self.max_tokens // 2  # Reserve half for other context

        for result in sorted_results:
            text = result.get("text", "")
            relevance = result.get("relevance", 0)
            item_tokens = self.count_tokens(text)
            
            if total_tokens + item_tokens <= budget:
                context_parts.append(f"[Memory - relevance: {relevance:.2f}]\n{text}")
                total_tokens += item_tokens
            elif item_tokens > 200:
                # Include truncated version
                truncated = text[:400] + "..."
                context_parts.append(f"[Memory - partial]\n{truncated}")
                total_tokens += self.count_tokens(truncated)

            if total_tokens >= budget:
                break

        return "\n\n".join(context_parts)

    def _trim_if_needed(self):
        """Trim working memory if over budget."""
        total = sum(item.tokens for item in self.items)
        
        if total <= self.max_tokens:
            return
        
        # Sort by priority (higher number = lower priority = trim first)
        self.items.sort(key=lambda x: (-x.priority, x.tokens), reverse=True)
        
        while total > self.max_tokens and self.items:
            removed = self.items.pop()
            total -= removed.tokens
            logger.debug(f"Trimmed from working memory: {removed.type} ({removed.tokens} tokens)")

    def get_summary(self) -> dict:
        """Return a summary of current working memory state."""
        return {
            "items": len(self.items),
            "total_tokens": sum(i.tokens for i in self.items),
            "max_tokens": self.max_tokens,
            "utilization": sum(i.tokens for i in self.items) / self.max_tokens,
            "types": list(set(i.type for i in self.items))
        }

    def clear(self):
        """Clear working memory (end of cycle)."""
        self.items = []