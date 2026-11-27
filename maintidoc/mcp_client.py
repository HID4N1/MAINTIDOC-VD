from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import settings
from .database import Database


def params(db_path: Path | str | None = None) -> StdioServerParameters:
    path = Path(db_path or settings.db_path).resolve()
    secret = Database(path).meta("caller_secret")
    env = dict(os.environ)
    env.update({"MAINTIDOC_DB_PATH": str(path), "MAINTIDOC_MCP_CALLER_SECRET": secret})
    return StdioServerParameters(command=sys.executable, args=["-m", "maintidoc.mcp_server"], cwd=str(settings.root), env=env)


def decode(result):
    if result.isError:
        message = result.content[0].text if result.content else "Erreur MCP"
        raise RuntimeError(message)
    if getattr(result, "structuredContent", None) is not None:
        value = result.structuredContent
        return value.get("result", value) if isinstance(value, dict) else value
    return json.loads(result.content[0].text)


async def discover(db_path=None) -> list[str]:
    async with stdio_client(params(db_path)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return [tool.name for tool in (await session.list_tools()).tools]


async def call(name: str, arguments: dict, db_path=None):
    async with stdio_client(params(db_path)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return decode(await session.call_tool(name, arguments))
