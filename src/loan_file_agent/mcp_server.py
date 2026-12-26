"""Read-only MCP tools, so another agent can look at prepared files but never change one."""

import os
import sqlite3
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from mcp.server import MCPServer

from loan_file_agent.store import Store


def build_server(folder: Path) -> MCPServer:
    server = MCPServer("loan-files")
    store = Store(folder)
    saver = SqliteSaver(sqlite3.connect(folder / "workflow.db", check_same_thread=False))

    @server.tool()
    def list_loan_files(limit: int = 20) -> list[dict[str, str]]:
        """List prepared loan files, newest first (at most 50)."""
        return store.files()[: max(1, min(limit, 50))]

    @server.tool()
    def get_loan_checks(file_id: str) -> dict[str, Any]:
        """Check results, calculated figures and suggestion for one loan file."""
        found = saver.get({"configurable": {"thread_id": file_id}})
        s = found["channel_values"] if found else {}
        return {k: s.get(k) for k in ("suggestion", "figures", "checks", "confirm")} if s else {"error": "no such file"}

    return server


def main() -> None:
    build_server(Path(os.environ.get("DATA_DIR", "data"))).run()


if __name__ == "__main__":
    main()
