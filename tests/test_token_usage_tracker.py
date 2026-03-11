"""Tests for TokenUsageTracker, TokenUsageTrackerTool, and TokenTrackingMiddleware."""

import asyncio
import ast
import json
import pathlib

import pytest

from backend.tools.token_usage_tracker import TokenUsageTracker, TokenUsageTrackerTool
from src.core.middlewares.token_tracking import TokenTrackingMiddleware


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_tracker():
    """Ensure each test starts with a clean tracker."""
    tracker = TokenUsageTracker()
    tracker.reset()
    yield tracker
    tracker.reset()


@pytest.fixture
def tool():
    return TokenUsageTrackerTool()


def _run(coro):
    """Helper to run an async coroutine synchronously."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# 1. TokenUsageTracker singleton behaviour
# ---------------------------------------------------------------------------

class TestTokenUsageTrackerSingleton:

    def test_singleton_identity(self):
        a = TokenUsageTracker()
        b = TokenUsageTracker()
        assert a is b

    def test_accumulate_single_model(self, reset_tracker):
        tracker = reset_tracker
        tracker.accumulate("gpt-4", prompt_tokens=100, completion_tokens=50, total_tokens=150)
        tracker.accumulate("gpt-4", prompt_tokens=200, completion_tokens=100, total_tokens=300)

        stats = tracker.get_stats()
        m = stats["models"]["gpt-4"]
        assert m["prompt_tokens"] == 300
        assert m["completion_tokens"] == 150
        assert m["total_tokens"] == 450

    def test_accumulate_multiple_models(self, reset_tracker):
        tracker = reset_tracker
        tracker.accumulate("gpt-4", prompt_tokens=100, completion_tokens=50, total_tokens=150)
        tracker.accumulate("claude-3", prompt_tokens=200, completion_tokens=80, total_tokens=280)
        tracker.accumulate("gpt-4", prompt_tokens=50, completion_tokens=25, total_tokens=75)

        stats = tracker.get_stats()
        assert "gpt-4" in stats["models"]
        assert "claude-3" in stats["models"]

        gpt4 = stats["models"]["gpt-4"]
        assert gpt4["prompt_tokens"] == 150
        assert gpt4["completion_tokens"] == 75
        assert gpt4["total_tokens"] == 225

        claude = stats["models"]["claude-3"]
        assert claude["prompt_tokens"] == 200
        assert claude["completion_tokens"] == 80
        assert claude["total_tokens"] == 280

    def test_grand_totals(self, reset_tracker):
        tracker = reset_tracker
        tracker.accumulate("gpt-4", prompt_tokens=100, completion_tokens=50, total_tokens=150)
        tracker.accumulate("claude-3", prompt_tokens=200, completion_tokens=80, total_tokens=280)

        totals = tracker.get_stats()["totals"]
        assert totals["prompt_tokens"] == 300
        assert totals["completion_tokens"] == 130
        assert totals["total_tokens"] == 430

    def test_reset_clears_all(self, reset_tracker):
        tracker = reset_tracker
        tracker.accumulate("gpt-4", prompt_tokens=500, completion_tokens=200, total_tokens=700)
        tracker.accumulate("claude-3", prompt_tokens=300, completion_tokens=100, total_tokens=400)
        tracker.reset()

        stats = tracker.get_stats()
        assert stats["models"] == {}
        assert stats["totals"]["prompt_tokens"] == 0
        assert stats["totals"]["completion_tokens"] == 0
        assert stats["totals"]["total_tokens"] == 0

    def test_stats_after_no_records(self, reset_tracker):
        stats = reset_tracker.get_stats()
        assert stats["models"] == {}
        assert stats["totals"]["total_tokens"] == 0

    def test_estimated_cost_present(self, reset_tracker):
        tracker = reset_tracker
        tracker.accumulate("gpt-4o", prompt_tokens=1000, completion_tokens=500, total_tokens=1500)
        stats = tracker.get_stats()
        assert "estimated_cost_usd" in stats["models"]["gpt-4o"]
        assert "estimated_cost_usd" in stats["totals"]
        assert stats["totals"]["estimated_cost_usd"] >= 0


# ---------------------------------------------------------------------------
# 2. TokenUsageTrackerTool execute
# ---------------------------------------------------------------------------

class TestTokenUsageTrackerTool:

    def test_tool_has_required_attributes(self, tool):
        assert hasattr(tool, "name")
        assert hasattr(tool, "description")
        assert hasattr(tool, "parameters_schema")
        assert tool.name == "token_usage_tracker"

    def test_get_stats_action(self, tool, reset_tracker):
        reset_tracker.accumulate("gpt-4", prompt_tokens=100, completion_tokens=50, total_tokens=150)

        result = _run(tool.execute(action="get_stats"))
        data = json.loads(result)
        assert data["totals"]["total_tokens"] == 150
        assert "gpt-4" in data["models"]

    def test_reset_action(self, tool, reset_tracker):
        reset_tracker.accumulate("gpt-4", prompt_tokens=100, completion_tokens=50, total_tokens=150)

        result = _run(tool.execute(action="reset"))
        data = json.loads(result)
        assert data["status"] == "ok"

        stats = reset_tracker.get_stats()
        assert stats["totals"]["total_tokens"] == 0
        assert stats["models"] == {}

    def test_get_stats_empty(self, tool):
        result = _run(tool.execute(action="get_stats"))
        data = json.loads(result)
        assert data["totals"]["total_tokens"] == 0
        assert data["models"] == {}

    def test_default_action_is_get_stats(self, tool, reset_tracker):
        reset_tracker.accumulate("gpt-4o-mini", prompt_tokens=10, completion_tokens=5, total_tokens=15)
        result = _run(tool.execute())
        data = json.loads(result)
        assert "models" in data
        assert "totals" in data

    def test_to_openai_schema(self, tool):
        schema = tool.to_openai_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "token_usage_tracker"
        assert "parameters" in schema["function"]


# ---------------------------------------------------------------------------
# 3. TokenTrackingMiddleware
# ---------------------------------------------------------------------------

class TestTokenTrackingMiddleware:

    def test_is_subclass_of_strategy_middleware(self):
        from backend.llm.middleware import StrategyMiddleware
        assert issubclass(TokenTrackingMiddleware, StrategyMiddleware)

    def test_can_instantiate(self):
        mw = TokenTrackingMiddleware()
        assert mw is not None

    def test_has_call_method(self):
        """StrategyMiddleware subclasses use __call__ as the entry point."""
        mw = TokenTrackingMiddleware()
        assert callable(mw)


# ---------------------------------------------------------------------------
# 4. Integration checks — registration and wiring
# ---------------------------------------------------------------------------

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestIntegrationWiring:

    def test_registered_in_tool_registry(self):
        """Verify bootstrap_llm registers token_usage_tracker in the registry."""
        source = (PROJECT_ROOT / "backend" / "llm" / "tool_registry.py").read_text(encoding="utf-8")
        # Check the import exists
        assert "from backend.tools.token_usage_tracker import TokenUsageTrackerTool" in source
        # Check it's registered in bootstrap_llm
        assert 'register_tool_class("token_usage_tracker", TokenUsageTrackerTool)' in source

    def test_importable_from_tool_module(self):
        from backend.tools.token_usage_tracker import TokenUsageTrackerTool as T
        assert T is not None
        assert T.name == "token_usage_tracker"

    def test_importable_from_middleware_module(self):
        from src.core.middlewares.token_tracking import TokenTrackingMiddleware as M
        assert M is not None

    def test_tool_in_main_py_imports(self):
        """Verify main.py imports TokenUsageTrackerTool (static AST check)."""
        source = (PROJECT_ROOT / "main.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported_names = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.names
            for alias in node.names
        }
        assert "TokenUsageTrackerTool" in imported_names, (
            f"TokenUsageTrackerTool not imported in main.py"
        )

    def test_tool_in_agent_bridge_imports(self):
        """Verify agent_bridge.py imports TokenUsageTrackerTool (static AST check)."""
        source = (PROJECT_ROOT / "src" / "tui" / "agent_bridge.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported_names = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.names
            for alias in node.names
        }
        assert "TokenUsageTrackerTool" in imported_names, (
            f"TokenUsageTrackerTool not imported in agent_bridge.py"
        )
