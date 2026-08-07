"""Run FlowVector MCP server over stdio (for Cursor / Claude Desktop)."""

from app.mcp.server import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")
