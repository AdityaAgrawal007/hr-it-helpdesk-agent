"""Our MCP server: four fixed tools over Postgres.  python -m mcp_server.server

The tools do NOT check who is asking. The agent does that before calling them,
so this server must be reachable by the agent alone. By default it listens on this
machine only; docker-compose sets MCP_HOST and publishes no port.
"""

import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from psycopg.rows import dict_row

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

LOCAL_NAMES = ["127.0.0.1", "localhost", "[::1]"]


def server_settings(url, host):
    """Where to listen (MCP_HOST) and which names callers may use (from MCP_URL).

    The SDK checks the Host header against DNS rebinding. Left alone it accepts only
    local names, or checks nothing at all when listening on 0.0.0.0, so say it here.
    """
    address = urlparse(url)
    names = dict.fromkeys(LOCAL_NAMES + ([address.hostname] if address.hostname else []))
    return {
        "host": host or "127.0.0.1",
        "port": address.port or 8000,
        "transport_security": TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[f"{name}:*" for name in names],
            allowed_origins=[f"http://{name}:*" for name in LOCAL_NAMES],
        ),
    }


mcp = FastMCP("helpdesk", **server_settings(os.getenv("MCP_URL", ""), os.getenv("MCP_HOST", "")))

NOT_FOUND = {"error": "not_found"}


def query_one(sql, *params):
    """Run one fixed query and return its first row as a dict, or None.

    Values are always passed separately from the SQL, never pasted into it.
    """
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


@mcp.tool()
def get_leave_balance(employee_id: str) -> dict:
    """Days of annual, sick and casual leave an employee has left."""
    row = query_one(
        "SELECT employee_id, annual, sick, casual FROM leave_balances WHERE employee_id = %s",
        employee_id,
    )
    return row or NOT_FOUND


@mcp.tool()
def get_employee_profile(employee_id: str) -> dict:
    """An employee's name, department and manager's name."""
    row = query_one(
        "SELECT e.employee_id, e.name, e.department, m.name AS manager "
        "FROM employees e LEFT JOIN employees m ON m.employee_id = e.manager_id "
        "WHERE e.employee_id = %s",
        employee_id,
    )
    return row or NOT_FOUND


@mcp.tool()
def is_direct_report(manager_id: str, employee_id: str) -> bool:
    """Whether the employee reports directly to this manager."""
    row = query_one(
        "SELECT 1 AS found FROM employees WHERE employee_id = %s AND manager_id = %s",
        employee_id,
        manager_id,
    )
    return row is not None


@mcp.tool()
def create_ticket(employee_id: str, category: str, summary: str) -> dict:
    """Open a helpdesk ticket (mock). category is "hr" or "it"."""
    if category not in ("hr", "it"):
        return {"error": "invalid_category"}
    # Inserts nothing if there is no such employee.
    row = query_one(
        "INSERT INTO tickets (employee_id, category, summary) "
        "SELECT employee_id, %s, %s FROM employees WHERE employee_id = %s "
        "RETURNING ticket_id, status",
        category,
        summary[:2000],
        employee_id,
    )
    return row or NOT_FOUND


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
