"""
Integration tests for ArxivSearchTool wiring.

Verifies the tool can be imported/instantiated and is registered
in all three integration points: tool_registry.py, main.py, agent_bridge.py.
"""

import os
import pytest

from backend.tools.base import BaseTool
from backend.tools.arxiv_search import ArxivSearchTool


WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def tool():
    return ArxivSearchTool()


# ── Unit: class interface ────────────────────────────────────────

class TestArxivSearchToolInterface:
    def test_inherits_base_tool(self):
        """ArxivSearchTool MUST inherit from BaseTool for framework conformance."""
        assert issubclass(ArxivSearchTool, BaseTool)

    def test_instantiation(self, tool):
        assert tool is not None

    def test_name(self, tool):
        assert tool.name == "arxiv_search"

    def test_description_non_empty(self, tool):
        assert isinstance(tool.description, str)
        assert len(tool.description) > 10

    def test_parameters_schema_has_query(self, tool):
        schema = tool.parameters_schema
        assert schema["type"] == "object"
        assert "query" in schema["properties"]
        assert "query" in schema["required"]

    def test_parameters_schema_has_max_results(self, tool):
        schema = tool.parameters_schema
        assert "max_results" in schema["properties"]
        assert schema["properties"]["max_results"]["type"] == "integer"

    def test_to_openai_schema(self, tool):
        s = tool.to_openai_schema()
        assert s["type"] == "function"
        assert s["function"]["name"] == "arxiv_search"


# ── Integration: wiring checks ──────────────────────────────────

def _read_source(relative_path: str) -> str:
    full = os.path.join(WORKSPACE, relative_path)
    with open(full, "r", encoding="utf-8") as f:
        return f.read()


class TestToolRegistryWiring:
    def test_arxiv_in_tool_registry(self):
        src = _read_source("backend/llm/tool_registry.py")
        assert "ArxivSearchTool" in src, (
            "ArxivSearchTool not found in tool_registry.py"
        )

    def test_arxiv_registered(self):
        src = _read_source("backend/llm/tool_registry.py")
        assert "arxiv_search" in src, (
            "arxiv_search key not found in tool_registry.py"
        )


class TestMainPyWiring:
    def test_arxiv_in_main(self):
        src = _read_source("main.py")
        assert "ArxivSearchTool" in src, (
            "ArxivSearchTool not found in main.py"
        )


class TestAgentBridgeWiring:
    def test_arxiv_in_agent_bridge(self):
        src = _read_source("src/tui/agent_bridge.py")
        assert "ArxivSearchTool" in src, (
            "ArxivSearchTool not found in agent_bridge.py"
        )
