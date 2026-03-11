"""Tests for CodeAnalysisTool."""

import json
import os
import tempfile

import pytest

from backend.tools.code_analysis import CodeAnalysisTool


@pytest.fixture
def tool():
    return CodeAnalysisTool()


SAMPLE_CODE = '''\
"""Module docstring."""

import os
from pathlib import Path
from typing import List, Optional

TOP_VAR = 42
annotated_var: int = 10


def standalone_func(x):
    """A standalone function."""
    if x > 0:
        return x
    elif x == 0:
        return 0
    else:
        return -x


async def async_func():
    """An async function."""
    pass


class MyClass:
    """A sample class."""

    def method_one(self):
        """First method."""
        for i in range(10):
            if i % 2 == 0:
                print(i)

    def method_two(self, a, b):
        """Second method."""
        return a and b or False
'''


@pytest.fixture
def sample_file(tmp_path):
    p = tmp_path / "sample.py"
    p.write_text(SAMPLE_CODE, encoding="utf-8")
    return str(p)


# ---- list_symbols ----

class TestListSymbols:
    def test_basic(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="list_symbols"))
        symbols = result["symbols"]
        names = [s["name"] for s in symbols]
        assert "standalone_func" in names
        assert "async_func" in names
        assert "MyClass" in names
        assert "TOP_VAR" in names
        assert "annotated_var" in names

    def test_types(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="list_symbols"))
        by_name = {s["name"]: s for s in result["symbols"]}
        assert by_name["standalone_func"]["type"] == "function"
        assert by_name["MyClass"]["type"] == "class"
        assert by_name["TOP_VAR"]["type"] == "variable"

    def test_line_numbers(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="list_symbols"))
        for sym in result["symbols"]:
            assert "line" in sym
            assert isinstance(sym["line"], int)
            assert sym["line"] > 0


# ---- get_imports ----

class TestGetImports:
    def test_basic(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="get_imports"))
        imports = result["imports"]
        modules = [i["module"] for i in imports]
        assert "os" in modules
        assert "pathlib" in modules
        assert "typing" in modules

    def test_from_import_names(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="get_imports"))
        typing_imp = [i for i in result["imports"] if i["module"] == "typing"][0]
        assert "List" in typing_imp["names"]
        assert "Optional" in typing_imp["names"]


# ---- get_structure ----

class TestGetStructure:
    def test_classes(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="get_structure"))
        classes = result["classes"]
        assert len(classes) == 1
        cls = classes[0]
        assert cls["name"] == "MyClass"
        assert cls["docstring"] == "A sample class."
        method_names = [m["name"] for m in cls["methods"]]
        assert "method_one" in method_names
        assert "method_two" in method_names

    def test_standalone_functions(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="get_structure"))
        func_names = [f["name"] for f in result["functions"]]
        assert "standalone_func" in func_names
        assert "async_func" in func_names

    def test_docstrings(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="get_structure"))
        sf = [f for f in result["functions"] if f["name"] == "standalone_func"][0]
        assert sf["docstring"] == "A standalone function."


# ---- complexity_score ----

class TestComplexityScore:
    def test_basic(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="complexity_score"))
        funcs = {f["name"]: f for f in result["functions"]}
        # standalone_func has if + elif + else → 2 branches (if, elif counted; else is default)
        assert funcs["standalone_func"]["complexity"] >= 3
        # async_func has no branches → complexity 1
        assert funcs["async_func"]["complexity"] == 1

    def test_method_two_bool_ops(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="complexity_score"))
        funcs = {f["name"]: f for f in result["functions"]}
        # method_two: `a and b or False` → BoolOp with and (1) + BoolOp with or (1) = base 1 + 2
        assert funcs["method_two"]["complexity"] >= 2

    def test_method_one_loop_and_if(self, tool, sample_file):
        result = json.loads(tool.execute(file_path=sample_file, operation="complexity_score"))
        funcs = {f["name"]: f for f in result["functions"]}
        # method_one: for + if → base 1 + 2 = 3
        assert funcs["method_one"]["complexity"] >= 3


# ---- error handling ----

class TestErrorHandling:
    def test_missing_file(self, tool):
        result = json.loads(tool.execute(file_path="/nonexistent/file.py", operation="list_symbols"))
        assert "error" in result
        assert "not found" in result["error"].lower()

    def test_non_python_file(self, tool, tmp_path):
        p = tmp_path / "data.txt"
        p.write_text("hello world")
        result = json.loads(tool.execute(file_path=str(p), operation="list_symbols"))
        assert "error" in result
        assert "not a python file" in result["error"].lower()

    def test_syntax_error(self, tool, tmp_path):
        p = tmp_path / "bad.py"
        p.write_text("def foo(\n  x = \n", encoding="utf-8")
        result = json.loads(tool.execute(file_path=str(p), operation="list_symbols"))
        assert "error" in result
        assert "line" in result


# ---- registration ----

class TestRegistration:
    def test_registered_in_tool_registry(self):
        from backend.llm.tool_registry import ToolRegistry
        from backend.tools.code_analysis import CodeAnalysisTool as CAT
        registry = ToolRegistry()
        registry.register_tool_class("code_analysis", CAT)
        tool = registry.create_tool("code_analysis")
        assert tool is not None
        assert tool.name == "code_analysis"
