"""Tests for MarkdownExportTool."""

import os

import pytest

from backend.tools.markdown_export import MarkdownExportTool


@pytest.fixture
def tool():
    return MarkdownExportTool()


# ---- file creation with valid inputs ----

class TestFileCreation:
    def test_creates_file(self, tool, tmp_path):
        out = str(tmp_path / "report.md")
        result = tool.execute(title="My Report", content="Hello world", output_path=out)
        assert os.path.isfile(out)
        assert "successfully" in result.lower()
        assert out in result

    def test_creates_parent_directories(self, tool, tmp_path):
        out = str(tmp_path / "sub" / "dir" / "deep.md")
        result = tool.execute(title="Deep", content="Nested", output_path=out)
        assert os.path.isfile(out)
        assert "successfully" in result.lower()

    def test_returns_absolute_path(self, tool, tmp_path):
        out = str(tmp_path / "abs.md")
        result = tool.execute(title="T", content="C", output_path=out)
        # The returned path should be absolute
        assert os.path.isabs(out)
        assert out in result


# ---- metadata header ----

class TestMetadataHeader:
    def test_contains_yaml_frontmatter(self, tool, tmp_path):
        out = str(tmp_path / "meta.md")
        tool.execute(title="Test Title", content="Body", output_path=out)
        text = open(out, encoding="utf-8").read()
        assert text.startswith("---\n")
        # Should have opening and closing ---
        parts = text.split("---")
        assert len(parts) >= 3  # before, frontmatter, after

    def test_contains_title_in_frontmatter(self, tool, tmp_path):
        out = str(tmp_path / "meta2.md")
        tool.execute(title="My Title", content="Body", output_path=out)
        text = open(out, encoding="utf-8").read()
        assert 'title: "My Title"' in text

    def test_contains_timestamp(self, tool, tmp_path):
        out = str(tmp_path / "meta3.md")
        tool.execute(title="T", content="Body", output_path=out)
        text = open(out, encoding="utf-8").read()
        assert "exported_at:" in text
        assert "UTC" in text


# ---- content formatting ----

class TestContentFormatting:
    def test_title_as_h1(self, tool, tmp_path):
        out = str(tmp_path / "fmt.md")
        tool.execute(title="Heading", content="Paragraph", output_path=out)
        text = open(out, encoding="utf-8").read()
        assert "# Heading" in text

    def test_content_preserved(self, tool, tmp_path):
        out = str(tmp_path / "fmt2.md")
        md_content = "## Section\n\n- item 1\n- item 2\n\n```python\nprint('hi')\n```"
        tool.execute(title="T", content=md_content, output_path=out)
        text = open(out, encoding="utf-8").read()
        assert "## Section" in text
        assert "- item 1" in text
        assert "print('hi')" in text

    def test_trailing_whitespace_stripped(self, tool, tmp_path):
        out = str(tmp_path / "fmt3.md")
        tool.execute(title="T", content="Body text   \n\n  ", output_path=out)
        text = open(out, encoding="utf-8").read()
        # Content should be rstripped, file should end with newline
        assert text.endswith("\n")
        assert not text.endswith("   \n\n  \n")


# ---- error handling ----

class TestErrorHandling:
    def test_empty_title(self, tool, tmp_path):
        out = str(tmp_path / "err.md")
        result = tool.execute(title="", content="Body", output_path=out)
        assert "error" in result.lower()

    def test_empty_content(self, tool, tmp_path):
        out = str(tmp_path / "err2.md")
        result = tool.execute(title="T", content="", output_path=out)
        assert "error" in result.lower()

    def test_empty_output_path(self, tool):
        result = tool.execute(title="T", content="Body", output_path="")
        assert "error" in result.lower()

    def test_non_md_extension(self, tool, tmp_path):
        out = str(tmp_path / "file.txt")
        result = tool.execute(title="T", content="Body", output_path=out)
        assert "error" in result.lower()
        assert ".md" in result

    def test_permission_denied(self, tool):
        # /proc is read-only on Linux; /System on macOS — use a path that should fail
        result = tool.execute(title="T", content="Body", output_path="/proc/fake/no.md")
        assert "error" in result.lower()


# ---- integration: registration ----

class TestRegistration:
    def test_registered_in_tool_registry(self):
        from backend.llm.tool_registry import ToolRegistry
        from backend.tools.markdown_export import MarkdownExportTool as MET
        registry = ToolRegistry()
        registry.register_tool_class("markdown_export", MET)
        tool = registry.create_tool("markdown_export")
        assert tool is not None
        assert tool.name == "markdown_export"

    def test_importable(self):
        from backend.tools.markdown_export import MarkdownExportTool
        tool = MarkdownExportTool()
        assert tool.name == "markdown_export"
        assert "markdown" in tool.description.lower()
        schema = tool.parameters_schema
        assert "title" in schema["properties"]
        assert "content" in schema["properties"]
        assert "output_path" in schema["properties"]
