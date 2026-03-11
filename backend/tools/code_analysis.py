"""
Code Analysis Tool — static analysis of Python files using stdlib `ast`.

Operations:
  list_symbols   — functions, classes, top-level variables with line numbers
  get_imports    — all import / from-import statements
  get_structure  — hierarchical view (classes → methods, standalone funcs, docstrings)
  complexity_score — simple cyclomatic complexity per function
"""

import ast
import json
import os
from typing import Any, Dict, List

from backend.tools.base import BaseTool
from backend.llm.decorators import schema_strict_validator, output_sanitizer


class CodeAnalysisTool(BaseTool):
    """Analyse Python source files without executing them."""

    @property
    def name(self) -> str:
        return "code_analysis"

    @property
    def description(self) -> str:
        return (
            "Statically analyse a Python file using the ast module. "
            "Supports four operations: list_symbols (functions, classes, variables), "
            "get_imports (import statements), get_structure (hierarchical class/method view), "
            "and complexity_score (cyclomatic complexity per function)."
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the Python file to analyse.",
                },
                "operation": {
                    "type": "string",
                    "description": "Analysis operation to perform.",
                    "enum": [
                        "list_symbols",
                        "get_imports",
                        "get_structure",
                        "complexity_score",
                    ],
                },
            },
            "required": ["file_path", "operation"],
        }

    # ------------------------------------------------------------------
    # execute
    # ------------------------------------------------------------------

    @schema_strict_validator
    @output_sanitizer(max_length=15000)
    def execute(self, **params) -> str:
        file_path: str = params["file_path"]
        operation: str = params["operation"]

        # --- validate file ---
        if not os.path.isfile(file_path):
            return json.dumps({"error": f"File not found: {file_path}"})

        if not file_path.endswith(".py"):
            return json.dumps(
                {"error": f"Not a Python file (expected .py extension): {file_path}"}
            )

        try:
            source = self._read_source(file_path)
        except UnicodeDecodeError as exc:
            return json.dumps({"error": f"Cannot decode file: {exc}"})

        try:
            tree = ast.parse(source, filename=file_path)
        except SyntaxError as exc:
            return json.dumps(
                {
                    "error": "Syntax error in file",
                    "file": file_path,
                    "line": exc.lineno,
                    "offset": exc.offset,
                    "message": str(exc.msg),
                }
            )

        dispatch = {
            "list_symbols": self._list_symbols,
            "get_imports": self._get_imports,
            "get_structure": self._get_structure,
            "complexity_score": self._complexity_score,
        }

        result = dispatch[operation](tree, source)
        return json.dumps(result, indent=2)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _read_source(path: str) -> str:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()

    # --- list_symbols ---------------------------------------------------

    @staticmethod
    def _list_symbols(tree: ast.Module, _source: str) -> Dict[str, Any]:
        symbols: List[Dict[str, Any]] = []
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.FunctionDef) or isinstance(
                node, ast.AsyncFunctionDef
            ):
                symbols.append(
                    {
                        "name": node.name,
                        "type": "function",
                        "line": node.lineno,
                    }
                )
            elif isinstance(node, ast.ClassDef):
                symbols.append(
                    {
                        "name": node.name,
                        "type": "class",
                        "line": node.lineno,
                    }
                )
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        symbols.append(
                            {
                                "name": target.id,
                                "type": "variable",
                                "line": node.lineno,
                            }
                        )
            elif isinstance(node, ast.AnnAssign) and isinstance(
                node.target, ast.Name
            ):
                symbols.append(
                    {
                        "name": node.target.id,
                        "type": "variable",
                        "line": node.lineno,
                    }
                )
        return {"file": "", "symbols": symbols}

    # --- get_imports ----------------------------------------------------

    @staticmethod
    def _get_imports(tree: ast.Module, _source: str) -> Dict[str, Any]:
        imports: List[Dict[str, Any]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(
                        {
                            "module": alias.name,
                            "names": [alias.asname or alias.name],
                            "line": node.lineno,
                        }
                    )
            elif isinstance(node, ast.ImportFrom):
                names = [a.asname or a.name for a in node.names]
                imports.append(
                    {
                        "module": node.module or "",
                        "names": names,
                        "line": node.lineno,
                    }
                )
        return {"file": "", "imports": imports}

    # --- get_structure --------------------------------------------------

    @staticmethod
    def _get_docstring(node: ast.AST) -> str:
        """Return the docstring of a node, or empty string."""
        return ast.get_docstring(node) or ""

    @classmethod
    def _get_structure(cls, tree: ast.Module, _source: str) -> Dict[str, Any]:
        classes: List[Dict[str, Any]] = []
        functions: List[Dict[str, Any]] = []

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.ClassDef):
                methods: List[Dict[str, Any]] = []
                for item in ast.iter_child_nodes(node):
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        methods.append(
                            {
                                "name": item.name,
                                "line": item.lineno,
                                "docstring": cls._get_docstring(item),
                            }
                        )
                classes.append(
                    {
                        "name": node.name,
                        "line": node.lineno,
                        "docstring": cls._get_docstring(node),
                        "methods": methods,
                    }
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(
                    {
                        "name": node.name,
                        "line": node.lineno,
                        "docstring": cls._get_docstring(node),
                    }
                )

        return {"file": "", "classes": classes, "functions": functions}

    # --- complexity_score -----------------------------------------------

    _COMPLEXITY_NODES = (
        ast.If,
        ast.For,
        ast.While,
        ast.ExceptHandler,
        ast.With,
        ast.Assert,
        ast.BoolOp,
        ast.IfExp,
    )

    @classmethod
    def _count_complexity(cls, node: ast.AST) -> int:
        """Count complexity-contributing nodes inside *node*."""
        count = 0
        for child in ast.walk(node):
            if isinstance(child, cls._COMPLEXITY_NODES):
                if isinstance(child, ast.BoolOp):
                    # each `and`/`or` adds (num_values - 1)
                    count += len(child.values) - 1
                else:
                    count += 1
        return count

    @classmethod
    def _complexity_score(cls, tree: ast.Module, _source: str) -> Dict[str, Any]:
        results: List[Dict[str, Any]] = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                complexity = 1 + cls._count_complexity(node)
                results.append(
                    {
                        "name": node.name,
                        "complexity": complexity,
                        "line": node.lineno,
                    }
                )

        return {"file": "", "functions": results}
