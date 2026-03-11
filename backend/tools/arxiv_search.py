"""
ArxivSearchTool — searches the arXiv preprint repository.

Allows agents to find academic papers by keyword, returning titles,
authors, summaries, and links.  Inherits from BaseTool so it plugs
into Langfuse tracing, path-variable resolution, and the standard
OpenAI function-calling schema automatically.
"""

from typing import Any, Dict
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from backend.tools.base import BaseTool


class ArxivSearchTool(BaseTool):
    """Search arXiv for academic papers by keyword query."""

    @property
    def name(self) -> str:
        return "arxiv_search"

    @property
    def description(self) -> str:
        return (
            "Search the arXiv preprint repository for academic papers. "
            "Returns titles, authors, summaries, and links for matching papers."
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query for arXiv papers",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default: 5)",
                    "default": 5,
                },
            },
            "required": ["query"],
        }

    # -- BaseTool provides to_openai_schema(), configure(), get_status_message()
    # so we do NOT redefine them here.

    def execute(self, **kwargs) -> Any:
        """
        Query the arXiv API and return a formatted list of papers.

        Args:
            query: Search string.
            max_results: Cap on returned papers (default 5).

        Returns:
            str: Formatted paper list, or an error message.
        """
        query: str = kwargs.get("query", "")
        max_results: int = int(kwargs.get("max_results", 5))

        if not query.strip():
            return "Error: query parameter is required and cannot be empty."

        try:
            encoded = urllib.parse.quote(query)
            url = (
                f"http://export.arxiv.org/api/query"
                f"?search_query=all:{encoded}"
                f"&start=0&max_results={max_results}"
            )

            req = urllib.request.Request(url, headers={"User-Agent": "nano-agent/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read().decode("utf-8")

            root = ET.fromstring(data)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            entries = root.findall("atom:entry", ns)

            if not entries:
                return f"No papers found for query: {query}"

            results = []
            for entry in entries:
                title = (entry.findtext("atom:title", "", ns) or "").strip().replace("\n", " ")
                summary = (entry.findtext("atom:summary", "", ns) or "").strip().replace("\n", " ")
                link = ""
                for lnk in entry.findall("atom:link", ns):
                    if lnk.get("type") == "text/html":
                        link = lnk.get("href", "")
                        break
                authors = [
                    a.findtext("atom:name", "", ns)
                    for a in entry.findall("atom:author", ns)
                ]

                results.append(
                    f"Title: {title}\n"
                    f"Authors: {', '.join(authors)}\n"
                    f"Link: {link}\n"
                    f"Summary: {summary[:300]}{'...' if len(summary) > 300 else ''}"
                )

            return f"Found {len(results)} papers:\n\n" + "\n\n---\n\n".join(results)

        except Exception as exc:
            return f"ArxivSearchTool error: {exc}"
