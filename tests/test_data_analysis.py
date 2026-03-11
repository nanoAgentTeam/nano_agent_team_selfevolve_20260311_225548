"""
Comprehensive tests for DataAnalysisTool.

Covers: describe, query (all filter operators, sort, limit),
aggregate (count, sum, mean), and edge cases.
"""

import csv
import json
import os
import pytest

from backend.tools.data_analysis import DataAnalysisTool


@pytest.fixture
def tool():
    return DataAnalysisTool()


# ── Fixture helpers ──────────────────────────────────────────────

@pytest.fixture
def sample_csv(tmp_path):
    """CSV with mixed numeric/text columns."""
    p = tmp_path / "sample.csv"
    rows = [
        {"name": "Alice", "age": "30", "city": "NYC", "score": "88.5"},
        {"name": "Bob", "age": "25", "city": "LA", "score": "92.0"},
        {"name": "Charlie", "age": "35", "city": "NYC", "score": "75.0"},
        {"name": "Diana", "age": "28", "city": "LA", "score": "95.5"},
        {"name": "Eve", "age": "30", "city": "Chicago", "score": "80.0"},
    ]
    with open(p, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "age", "city", "score"])
        writer.writeheader()
        writer.writerows(rows)
    return str(p)


@pytest.fixture
def sample_json(tmp_path):
    """JSON array with same data as sample_csv."""
    p = tmp_path / "sample.json"
    data = [
        {"name": "Alice", "age": 30, "city": "NYC", "score": 88.5},
        {"name": "Bob", "age": 25, "city": "LA", "score": 92.0},
        {"name": "Charlie", "age": 35, "city": "NYC", "score": 75.0},
        {"name": "Diana", "age": 28, "city": "LA", "score": 95.5},
        {"name": "Eve", "age": 30, "city": "Chicago", "score": 80.0},
    ]
    p.write_text(json.dumps(data), encoding="utf-8")
    return str(p)


@pytest.fixture
def empty_csv(tmp_path):
    """CSV with header only, no data rows."""
    p = tmp_path / "empty.csv"
    p.write_text("name,age,city\n", encoding="utf-8")
    return str(p)


@pytest.fixture
def empty_json(tmp_path):
    """JSON with empty array."""
    p = tmp_path / "empty.json"
    p.write_text("[]", encoding="utf-8")
    return str(p)


# ── Describe operation ───────────────────────────────────────────

class TestDescribe:
    def test_describe_csv_row_count(self, tool, sample_csv):
        result = tool.execute(file_path=sample_csv, operation="describe")
        assert "**Rows**: 5" in result

    def test_describe_csv_columns_listed(self, tool, sample_csv):
        result = tool.execute(file_path=sample_csv, operation="describe")
        assert "name" in result
        assert "age" in result
        assert "city" in result
        assert "score" in result

    def test_describe_csv_column_count(self, tool, sample_csv):
        result = tool.execute(file_path=sample_csv, operation="describe")
        assert "**Columns** (4)" in result

    def test_describe_numeric_stats(self, tool, sample_csv):
        result = tool.execute(file_path=sample_csv, operation="describe")
        # age and score are numeric; should have mean, median, min, max, std
        assert "(numeric)" in result
        assert "mean=" in result
        assert "median=" in result
        assert "min=" in result
        assert "max=" in result
        assert "std=" in result

    def test_describe_text_column_unique(self, tool, sample_csv):
        result = tool.execute(file_path=sample_csv, operation="describe")
        # name has 5 unique, city has 3 unique
        assert "(text)" in result
        assert "unique values" in result

    def test_describe_json(self, tool, sample_json):
        result = tool.execute(file_path=sample_json, operation="describe")
        assert "**Rows**: 5" in result
        assert "name" in result

    def test_describe_numeric_accuracy(self, tool, sample_csv):
        """Verify actual computed stats for the age column (25,28,30,30,35)."""
        result = tool.execute(file_path=sample_csv, operation="describe")
        # mean of age = 29.60
        assert "29.60" in result


# ── Query operation ──────────────────────────────────────────────

class TestQuery:
    # -- Filter operators --

    def test_query_eq(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="city", filter_operator="eq", filter_value="NYC",
        )
        assert "Alice" in result
        assert "Charlie" in result
        assert "Bob" not in result

    def test_query_ne(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="city", filter_operator="ne", filter_value="NYC",
        )
        assert "Bob" in result
        assert "Diana" in result
        assert "Eve" in result
        # Alice and Charlie are NYC, should be excluded
        assert "Alice" not in result
        assert "Charlie" not in result

    def test_query_gt_numeric(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="age", filter_operator="gt", filter_value="30",
        )
        assert "Charlie" in result  # age 35
        assert "Alice" not in result  # age 30, not > 30

    def test_query_lt_numeric(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="age", filter_operator="lt", filter_value="30",
        )
        assert "Bob" in result  # 25
        assert "Diana" in result  # 28
        assert "Alice" not in result  # 30

    def test_query_gte_numeric(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="age", filter_operator="gte", filter_value="30",
        )
        assert "Alice" in result  # 30
        assert "Eve" in result  # 30
        assert "Charlie" in result  # 35
        assert "Bob" not in result  # 25

    def test_query_lte_numeric(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="age", filter_operator="lte", filter_value="28",
        )
        assert "Bob" in result  # 25
        assert "Diana" in result  # 28
        assert "Charlie" not in result  # 35

    def test_query_contains(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="name", filter_operator="contains", filter_value="li",
        )
        assert "Alice" in result  # "li" in "Alice"
        assert "Charlie" in result  # "li" in "Charlie"
        assert "Bob" not in result

    # -- Sorting --

    def test_query_sort_asc(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            sort_column="age", sort_order="asc",
        )
        lines = result.strip().split("\n")
        # Data rows start after header + separator (index 2+)
        data_lines = [l for l in lines if l.startswith("|") and "---" not in l][1:]
        ages = []
        for line in data_lines:
            parts = [p.strip() for p in line.split("|") if p.strip()]
            ages.append(float(parts[1]))  # age is second column
        assert ages == sorted(ages)

    def test_query_sort_desc(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            sort_column="score", sort_order="desc",
        )
        lines = result.strip().split("\n")
        data_lines = [l for l in lines if l.startswith("|") and "---" not in l][1:]
        scores = []
        for line in data_lines:
            parts = [p.strip() for p in line.split("|") if p.strip()]
            scores.append(float(parts[3]))  # score is fourth column
        assert scores == sorted(scores, reverse=True)

    # -- Limit --

    def test_query_limit(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query", limit=2,
        )
        assert "**2 row(s) returned**" in result

    def test_query_default_limit(self, tool, sample_csv):
        """Default limit is 10; with 5 rows we get all 5."""
        result = tool.execute(file_path=sample_csv, operation="query")
        assert "**5 row(s) returned**" in result

    def test_query_no_results(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="city", filter_operator="eq", filter_value="Tokyo",
        )
        assert "0 rows" in result


# ── Aggregate operation ──────────────────────────────────────────

class TestAggregate:
    def test_aggregate_count(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_function="count",
        )
        assert "3 group(s)" in result  # NYC, LA, Chicago
        assert "Chicago" in result
        assert "LA" in result
        assert "NYC" in result

    def test_aggregate_count_values(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_function="count",
        )
        # NYC=2, LA=2, Chicago=1
        lines = result.strip().split("\n")
        data_lines = [l for l in lines if l.startswith("|") and "---" not in l][1:]
        counts = {}
        for line in data_lines:
            parts = [p.strip() for p in line.split("|") if p.strip()]
            counts[parts[0]] = int(parts[1])
        assert counts["NYC"] == 2
        assert counts["LA"] == 2
        assert counts["Chicago"] == 1

    def test_aggregate_sum(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_column="score", agg_function="sum",
        )
        assert "3 group(s)" in result
        # LA: 92.0 + 95.5 = 187.50
        assert "187.50" in result

    def test_aggregate_mean(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_column="score", agg_function="mean",
        )
        # NYC mean: (88.5 + 75.0) / 2 = 81.75
        assert "81.75" in result

    def test_aggregate_missing_group_by(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            agg_function="count",
        )
        assert "Error" in result
        assert "group_by" in result

    def test_aggregate_missing_agg_function(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city",
        )
        assert "Error" in result
        assert "agg_function" in result

    def test_aggregate_sum_missing_agg_column(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_function="sum",
        )
        assert "Error" in result
        assert "agg_column" in result

    def test_aggregate_nonexistent_group_column(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="nonexistent", agg_function="count",
        )
        assert "Error" in result
        assert "not found" in result

    def test_aggregate_nonexistent_agg_column(self, tool, sample_csv):
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_column="nonexistent", agg_function="sum",
        )
        assert "Error" in result
        assert "not found" in result

    def test_aggregate_non_numeric_sum(self, tool, sample_csv):
        """Sum on a text column should return N/A."""
        result = tool.execute(
            file_path=sample_csv, operation="aggregate",
            group_by="city", agg_column="name", agg_function="sum",
        )
        assert "N/A" in result


# ── Edge cases ───────────────────────────────────────────────────

class TestEdgeCases:
    def test_file_not_found(self, tool, tmp_path):
        result = tool.execute(
            file_path=str(tmp_path / "nonexistent.csv"), operation="describe",
        )
        assert "Error" in result
        assert "not found" in result

    def test_unsupported_extension(self, tool, tmp_path):
        p = tmp_path / "data.xlsx"
        p.write_text("dummy", encoding="utf-8")
        result = tool.execute(file_path=str(p), operation="describe")
        assert "Error" in result
        assert "Unsupported" in result

    def test_empty_csv_no_data(self, tool, empty_csv):
        result = tool.execute(file_path=empty_csv, operation="describe")
        assert "Error" in result
        assert "no data" in result

    def test_empty_json_no_data(self, tool, empty_json):
        result = tool.execute(file_path=empty_json, operation="describe")
        assert "Error" in result
        assert "no data" in result

    def test_json_single_object(self, tool, tmp_path):
        """JSON with a single dict (not array) should still work."""
        p = tmp_path / "single.json"
        p.write_text(json.dumps({"name": "Alice", "age": 30}), encoding="utf-8")
        result = tool.execute(file_path=str(p), operation="describe")
        assert "**Rows**: 1" in result
        assert "name" in result

    def test_query_filter_on_missing_column(self, tool, sample_csv):
        """Filtering on a column that doesn't exist returns 0 rows (no match)."""
        result = tool.execute(
            file_path=sample_csv, operation="query",
            filter_column="nonexistent", filter_operator="eq", filter_value="x",
        )
        assert "0 rows" in result

    def test_tool_name(self, tool):
        assert tool.name == "data_analysis"

    def test_tool_description(self, tool):
        assert "CSV" in tool.description or "csv" in tool.description.lower()

    def test_parameters_schema_required(self, tool):
        schema = tool.parameters_schema
        assert "file_path" in schema["required"]
        assert "operation" in schema["required"]
