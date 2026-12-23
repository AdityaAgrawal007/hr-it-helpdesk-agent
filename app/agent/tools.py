"""The four MCP tools as ordinary Python methods."""

import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class McpTools:
    def __init__(self, url=None):
        url = url or os.getenv("MCP_URL") or "http://127.0.0.1:8000/mcp"
        self.client = MultiServerMCPClient({"helpdesk": {"transport": "streamable_http", "url": url}})

    async def _call(self, name, arguments):
        tools = {tool.name: tool for tool in await self.client.get_tools()}
        content = await tools[name].ainvoke(arguments)
        # The result arrives as JSON text, either bare or inside a text block.
        return json.loads(content if isinstance(content, str) else content[0]["text"])

    def call(self, name, **arguments):
        return asyncio.run(self._call(name, arguments))

    def get_leave_balance(self, employee_id):
        return self.call("get_leave_balance", employee_id=employee_id)

    def get_employee_profile(self, employee_id):
        return self.call("get_employee_profile", employee_id=employee_id)

    def is_direct_report(self, manager_id, employee_id):
        return self.call("is_direct_report", manager_id=manager_id, employee_id=employee_id)

    def create_ticket(self, employee_id, category, summary):
        return self.call("create_ticket", employee_id=employee_id, category=category, summary=summary)
