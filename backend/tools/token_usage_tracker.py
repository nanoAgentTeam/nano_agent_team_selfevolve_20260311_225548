"""
TokenUsageTracker — tracks LLM token usage and estimated costs per model.

Provides:
- A singleton `TokenUsageTracker` that accumulates usage data across calls
- A `TokenUsageTrackerTool(BaseTool)` that agents can invoke to query stats
"""

import json
import threading
from typing import Any

from backend.tools.base import BaseTool


# Approximate cost rates per 1M tokens: (prompt_cost, completion_cost)
_COST_RATES: dict[str, tuple[float, float]] = {
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "claude-3.5-sonnet": (3.00, 15.00),
    "claude-3-5-sonnet": (3.00, 15.00),
}
_DEFAULT_COST_RATE: tuple[float, float] = (1.00, 3.00)


class TokenUsageTracker:
    """Singleton that accumulates token usage data across LLM calls."""

    _instance: "TokenUsageTracker | None" = None
    _lock = threading.Lock()

    def __new__(cls) -> "TokenUsageTracker":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    inst = super().__new__(cls)
                    inst._data: dict[str, dict[str, int]] = {}
                    inst._data_lock = threading.Lock()
                    cls._instance = inst
        return cls._instance

    def accumulate(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
    ) -> None:
        """Add token usage for a given model."""
        with self._data_lock:
            if model not in self._data:
                self._data[model] = {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                }
            self._data[model]["prompt_tokens"] += prompt_tokens
            self._data[model]["completion_tokens"] += completion_tokens
            self._data[model]["total_tokens"] += total_tokens

    def get_stats(self) -> dict[str, Any]:
        """Return per-model breakdown and grand totals with estimated costs."""
        with self._data_lock:
            models: dict[str, Any] = {}
            grand_prompt = 0
            grand_completion = 0
            grand_total = 0
            grand_cost = 0.0

            for model, counts in self._data.items():
                prompt_rate, completion_rate = self._cost_rate(model)
                prompt_cost = counts["prompt_tokens"] * prompt_rate / 1_000_000
                completion_cost = (
                    counts["completion_tokens"] * completion_rate / 1_000_000
                )
                model_cost = prompt_cost + completion_cost

                models[model] = {
                    "prompt_tokens": counts["prompt_tokens"],
                    "completion_tokens": counts["completion_tokens"],
                    "total_tokens": counts["total_tokens"],
                    "estimated_cost_usd": round(model_cost, 6),
                }

                grand_prompt += counts["prompt_tokens"]
                grand_completion += counts["completion_tokens"]
                grand_total += counts["total_tokens"]
                grand_cost += model_cost

            return {
                "models": models,
                "totals": {
                    "prompt_tokens": grand_prompt,
                    "completion_tokens": grand_completion,
                    "total_tokens": grand_total,
                    "estimated_cost_usd": round(grand_cost, 6),
                },
            }

    def reset(self) -> None:
        """Clear all accumulated data."""
        with self._data_lock:
            self._data.clear()

    @staticmethod
    def _cost_rate(model: str) -> tuple[float, float]:
        """Look up cost rate for a model, falling back to default."""
        model_lower = model.lower()
        for key, rate in _COST_RATES.items():
            if key in model_lower:
                return rate
        return _DEFAULT_COST_RATE


class TokenUsageTrackerTool(BaseTool):
    """Tool that lets agents query current session token usage and costs."""

    name = "token_usage_tracker"
    description = (
        "Shows current session LLM token usage and estimated costs, "
        "broken down by model. Supports 'get_stats' (default) to view "
        "usage, or 'reset' to clear accumulated data."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["get_stats", "reset"],
                "description": "Action to perform. Default: get_stats",
            }
        },
        "required": [],
    }

    def __init__(self) -> None:
        self._tracker = TokenUsageTracker()

    async def execute(self, **kwargs: Any) -> str:
        action = kwargs.get("action", "get_stats")
        if action == "reset":
            self._tracker.reset()
            return json.dumps({"status": "ok", "message": "Token usage stats reset."})
        stats = self._tracker.get_stats()
        return json.dumps(stats, indent=2)
