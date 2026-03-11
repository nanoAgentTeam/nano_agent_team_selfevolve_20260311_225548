"""
MarkdownExportTool — export structured content to well-formatted Markdown files
with metadata headers (timestamp, title).
"""

import os
from datetime import datetime, timezone
from backend.tools.base import BaseTool


class MarkdownExportTool(BaseTool):
    """Tool that exports content to a Markdown file with a metadata header."""

    @property
    def name(self) -> str:
        return "markdown_export"

    @property
    def description(self) -> str:
        return (
            "Export structured content to a well-formatted Markdown file with a "
            "metadata header containing timestamp and title. Useful for saving "
            "conversation summaries, reports, analysis results, or any structured "
            "text to a .md file."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "The title for the Markdown document. Will appear in the metadata header and as an H1 heading.",
                },
                "content": {
                    "type": "string",
                    "description": "The Markdown content to write to the file. Can include any valid Markdown formatting.",
                },
                "output_path": {
                    "type": "string",
                    "description": "The absolute file path where the Markdown file will be saved. Must end with .md extension.",
                },
            },
            "required": ["title", "content", "output_path"],
            "additionalProperties": False,
        }

    def execute(self, **kwargs) -> str:
        title = kwargs.get("title", "").strip()
        content = kwargs.get("content", "")
        output_path = kwargs.get("output_path", "").strip()

        # --- Validation ---
        if not title:
            return "Error: 'title' is required and cannot be empty."
        if not content:
            return "Error: 'content' is required and cannot be empty."
        if not output_path:
            return "Error: 'output_path' is required and cannot be empty."
        if not output_path.endswith(".md"):
            return "Error: 'output_path' must end with .md extension."

        # Resolve to absolute path
        output_path = os.path.abspath(output_path)

        # --- Build the document ---
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        lines = [
            "---",
            f"title: \"{title}\"",
            f"exported_at: \"{timestamp}\"",
            "---",
            "",
            f"# {title}",
            "",
            content.rstrip(),
            "",
        ]
        document = "\n".join(lines)

        # --- Write to disk ---
        try:
            parent_dir = os.path.dirname(output_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(document)
        except PermissionError:
            return f"Error: Permission denied when writing to '{output_path}'."
        except OSError as exc:
            return f"Error: Could not write file — {exc}"

        return f"Markdown file exported successfully to {output_path}"
