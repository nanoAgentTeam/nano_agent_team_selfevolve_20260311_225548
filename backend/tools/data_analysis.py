"""
Data Analysis Tool

Provides structured data analysis capabilities for CSV and JSON files
using only Python stdlib (csv, json, statistics, os, pathlib).
Supports three operations: describe, query, and aggregate.
"""

import csv
import json
import os
import statistics
from pathlib import Path
from typing import Dict, Any, List, Optional

from backend.tools.base import BaseTool
from backend.llm.decorators import schema_strict_validator, output_sanitizer


class DataAnalysisTool(BaseTool):
    """Analyze CSV and JSON data files: describe schema, query/filter rows, aggregate groups."""

    @property
    def name(self) -> str:
        return "data_analysis"

    @property
    def description(self) -> str:
        return (
            "Analyze structured data files (CSV or JSON). "
            "Operations: 'describe' returns schema and summary statistics; "
            "'query' filters, sorts, and limits rows; "
            "'aggregate' groups by a column and computes count/sum/mean."
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Path to a CSV or JSON file to analyze."
                },
                "operation": {
                    "type": "string",
                    "enum": ["describe", "query", "aggregate"],
                    "description": "The analysis operation to perform."
                },
                "filter_column": {
                    "type": "string",
                    "description": "Column name to filter on (for query)."
                },
                "filter_operator": {
                    "type": "string",
                    "enum": ["eq", "ne", "gt", "lt", "gte", "lte", "contains"],
                    "description": "Comparison operator for filtering (for query)."
                },
                "filter_value": {
                    "type": "string",
                    "description": "Value to compare against (for query)."
                },
                "sort_column": {
                    "type": "string",
                    "description": "Column name to sort results by (for query)."
                },
                "sort_order": {
                    "type": "string",
                    "enum": ["asc", "desc"],
                    "description": "Sort direction: 'asc' or 'desc' (default 'asc')."
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of rows to return (default 10)."
                },
                "group_by": {
                    "type": "string",
                    "description": "Column name to group by (for aggregate)."
                },
                "agg_column": {
                    "type": "string",
                    "description": "Column name to aggregate (for aggregate)."
                },
                "agg_function": {
                    "type": "string",
                    "enum": ["count", "sum", "mean"],
                    "description": "Aggregation function to apply (for aggregate)."
                }
            },
            "required": ["file_path", "operation"],
            "additionalProperties": False
        }

    @schema_strict_validator
    @output_sanitizer(max_length=15000)
    def execute(self, **kwargs) -> str:
        file_path = kwargs["file_path"]
        operation = kwargs["operation"]

        if not os.path.isfile(file_path):
            return f"Error: File not found: {file_path}"

        ext = Path(file_path).suffix.lower()
        if ext not in (".csv", ".json"):
            return f"Error: Unsupported file type '{ext}'. Only .csv and .json are supported."

        try:
            rows = self._load_file(file_path, ext)
        except Exception as e:
            return f"Error loading file: {e}"

        if not rows:
            return "Error: File contains no data rows."

        if operation == "describe":
            return self._describe(rows)
        elif operation == "query":
            return self._query(rows, kwargs)
        elif operation == "aggregate":
            return self._aggregate(rows, kwargs)
        else:
            return f"Error: Unknown operation '{operation}'."

    # ── File loading ──────────────────────────────────────────────

    def _load_file(self, file_path: str, ext: str) -> List[Dict[str, str]]:
        if ext == ".csv":
            return self._load_csv(file_path)
        else:
            return self._load_json(file_path)

    @staticmethod
    def _load_csv(file_path: str) -> List[Dict[str, str]]:
        with open(file_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            return list(reader)

    @staticmethod
    def _load_json(file_path: str) -> List[Dict[str, str]]:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [{str(k): str(v) for k, v in row.items()} for row in data if isinstance(row, dict)]
        if isinstance(data, dict):
            # Single object → wrap in list
            return [{str(k): str(v) for k, v in data.items()}]
        return []

    # ── Helpers ───────────────────────────────────────────────────

    @staticmethod
    def _try_float(value: str) -> Optional[float]:
        """Attempt to parse a string as float; return None on failure."""
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _numeric_values(rows: List[Dict[str, str]], col: str) -> List[float]:
        """Extract all parseable numeric values for a column."""
        vals = []
        for row in rows:
            v = DataAnalysisTool._try_float(row.get(col, ""))
            if v is not None:
                vals.append(v)
        return vals

    @staticmethod
    def _format_table(rows: List[Dict[str, str]], columns: List[str]) -> str:
        """Render rows as a simple markdown table."""
        if not rows or not columns:
            return "(no data)"
        # Header
        header = "| " + " | ".join(columns) + " |"
        sep = "| " + " | ".join("---" for _ in columns) + " |"
        lines = [header, sep]
        for row in rows:
            line = "| " + " | ".join(str(row.get(c, "")) for c in columns) + " |"
            lines.append(line)
        return "\n".join(lines)

    # ── Operations ────────────────────────────────────────────────

    def _describe(self, rows: List[Dict[str, str]]) -> str:
        columns = list(rows[0].keys())
        row_count = len(rows)

        parts = [f"**Rows**: {row_count}", f"**Columns** ({len(columns)}): {', '.join(columns)}", ""]

        # Detect types and compute stats for numeric columns
        parts.append("### Column Details")
        for col in columns:
            nums = self._numeric_values(rows, col)
            ratio = len(nums) / row_count if row_count else 0
            if ratio >= 0.5 and len(nums) >= 2:
                col_type = "numeric"
                med = statistics.median(nums)
                mn = min(nums)
                mx = max(nums)
                avg = statistics.mean(nums)
                std = statistics.stdev(nums) if len(nums) >= 2 else 0.0
                parts.append(
                    f"- **{col}** (numeric): mean={avg:.2f}, median={med:.2f}, "
                    f"min={mn:.2f}, max={mx:.2f}, std={std:.2f}"
                )
            else:
                unique = len(set(row.get(col, "") for row in rows))
                parts.append(f"- **{col}** (text): {unique} unique values")

        return "\n".join(parts)

    def _query(self, rows: List[Dict[str, str]], params: Dict[str, Any]) -> str:
        filtered = rows

        # Apply filter
        f_col = params.get("filter_column")
        f_op = params.get("filter_operator")
        f_val = params.get("filter_value")

        if f_col and f_op and f_val is not None:
            filtered = self._apply_filter(filtered, f_col, f_op, f_val)

        # Sort
        sort_col = params.get("sort_column")
        if sort_col and sort_col in (filtered[0].keys() if filtered else []):
            reverse = params.get("sort_order", "asc") == "desc"
            filtered = sorted(
                filtered,
                key=lambda r: self._sort_key(r.get(sort_col, "")),
                reverse=reverse,
            )

        # Limit
        limit = params.get("limit", 10)
        if not isinstance(limit, int) or limit < 1:
            limit = 10
        filtered = filtered[:limit]

        if not filtered:
            return "Query returned 0 rows."

        columns = list(rows[0].keys())
        return f"**{len(filtered)} row(s) returned**\n\n{self._format_table(filtered, columns)}"

    def _apply_filter(
        self, rows: List[Dict[str, str]], col: str, op: str, val: str
    ) -> List[Dict[str, str]]:
        result = []
        for row in rows:
            cell = row.get(col, "")
            if self._compare(cell, op, val):
                result.append(row)
        return result

    def _compare(self, cell: str, op: str, val: str) -> bool:
        # Try numeric comparison first
        cell_f = self._try_float(cell)
        val_f = self._try_float(val)

        if cell_f is not None and val_f is not None:
            ops = {
                "eq": cell_f == val_f,
                "ne": cell_f != val_f,
                "gt": cell_f > val_f,
                "lt": cell_f < val_f,
                "gte": cell_f >= val_f,
                "lte": cell_f <= val_f,
                "contains": val.lower() in cell.lower(),
            }
        else:
            ops = {
                "eq": cell == val,
                "ne": cell != val,
                "gt": cell > val,
                "lt": cell < val,
                "gte": cell >= val,
                "lte": cell <= val,
                "contains": val.lower() in cell.lower(),
            }
        return ops.get(op, False)

    @staticmethod
    def _sort_key(value: str):
        """Return float if parseable, else lowercase string for sorting."""
        try:
            return (0, float(value))
        except (ValueError, TypeError):
            return (1, value.lower())

    def _aggregate(self, rows: List[Dict[str, str]], params: Dict[str, Any]) -> str:
        group_col = params.get("group_by")
        agg_col = params.get("agg_column")
        agg_fn = params.get("agg_function")

        if not group_col:
            return "Error: 'group_by' is required for aggregate operation."
        if not agg_fn:
            return "Error: 'agg_function' is required for aggregate operation."
        if agg_fn in ("sum", "mean") and not agg_col:
            return f"Error: 'agg_column' is required for agg_function='{agg_fn}'."

        columns = list(rows[0].keys())
        if group_col not in columns:
            return f"Error: group_by column '{group_col}' not found. Available: {', '.join(columns)}"
        if agg_col and agg_col not in columns:
            return f"Error: agg_column '{agg_col}' not found. Available: {', '.join(columns)}"

        # Build groups
        groups: Dict[str, List[Dict[str, str]]] = {}
        for row in rows:
            key = row.get(group_col, "")
            groups.setdefault(key, []).append(row)

        # Compute aggregation
        result_rows = []
        for key, group in sorted(groups.items()):
            entry = {group_col: key}
            if agg_fn == "count":
                entry["count"] = str(len(group))
            elif agg_fn == "sum":
                vals = self._numeric_values(group, agg_col)
                entry[f"sum_{agg_col}"] = f"{sum(vals):.2f}" if vals else "N/A"
            elif agg_fn == "mean":
                vals = self._numeric_values(group, agg_col)
                entry[f"mean_{agg_col}"] = f"{statistics.mean(vals):.2f}" if vals else "N/A"
            result_rows.append(entry)

        if not result_rows:
            return "Aggregation returned 0 groups."

        out_cols = list(result_rows[0].keys())
        return f"**{len(result_rows)} group(s)**\n\n{self._format_table(result_rows, out_cols)}"

    def get_status_message(self, **kwargs) -> str:
        op = kwargs.get("operation", "analyze")
        fp = kwargs.get("file_path", "data")
        return f"\n\n📊 Analyzing data ({op}): {os.path.basename(fp)}...\n"
