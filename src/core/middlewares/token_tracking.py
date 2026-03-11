"""
TokenTrackingMiddleware — intercepts LLM stream events to capture token usage.

Wraps the next middleware/engine call, yields all events through, and after
the stream completes, extracts usage data from the final chunk and feeds it
to the TokenUsageTracker singleton.
"""

import logging
from typing import Any, Generator

from backend.llm.middleware import StrategyMiddleware
from backend.tools.token_usage_tracker import TokenUsageTracker

logger = logging.getLogger(__name__)


class TokenTrackingMiddleware(StrategyMiddleware):
    """Middleware that extracts token usage from streamed LLM responses."""

    def __init__(self) -> None:
        self._tracker = TokenUsageTracker()

    def __call__(
        self, session: Any, next_call: Any
    ) -> Generator[Any, None, None]:
        """Yield all events from next_call, then extract usage data."""
        usage_data = None
        model = getattr(session, "model", None) or "unknown"

        for event in next_call(session):
            # Check each chunk for usage info (OpenAI puts it on the final chunk)
            chunk_usage = getattr(event, "usage", None)
            if chunk_usage is not None:
                usage_data = chunk_usage
            yield event

        # After stream completes, accumulate usage if found
        if usage_data is not None:
            try:
                prompt_tokens = getattr(usage_data, "prompt_tokens", 0) or 0
                completion_tokens = getattr(usage_data, "completion_tokens", 0) or 0
                total_tokens = getattr(usage_data, "total_tokens", 0) or 0

                if total_tokens == 0:
                    total_tokens = prompt_tokens + completion_tokens

                if prompt_tokens > 0 or completion_tokens > 0:
                    self._tracker.accumulate(
                        model=model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                    )
                    logger.debug(
                        "Token usage tracked: model=%s prompt=%d completion=%d total=%d",
                        model,
                        prompt_tokens,
                        completion_tokens,
                        total_tokens,
                    )
            except Exception as e:
                logger.warning("Failed to extract token usage: %s", e)
