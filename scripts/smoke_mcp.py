"""Start the MCP server over stdio, list tools, call analyze_video on a URL or file.

Usage: uv run python scripts/smoke_mcp.py <url-or-file> [max_frames]
"""

import asyncio
import sys

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main(source: str, frames: int) -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "video_analyzer.server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("tools:", [t.name for t in tools.tools])
            result = await session.call_tool("analyze_video", {"url": source, "max_frames": frames},
                                             read_timeout_seconds=600)
            print("isError:", result.is_error)
            for block in result.content:
                if block.type == "text":
                    print(block.text[:1500])
                else:
                    print(f"<{block.type} {getattr(block, 'mime_type', '')} {len(getattr(block, 'data', ''))} b64 chars>")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4))
