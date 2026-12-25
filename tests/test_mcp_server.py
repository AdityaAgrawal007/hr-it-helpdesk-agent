"""Tests for the database (db/) and our MCP server (mcp_server/server.py).

Interface:
    mcp_server.server.mcp      the FastMCP server, offering exactly four tools.
    The tools are also plain functions, so the tests can call them directly:

    get_leave_balance(employee_id)
        -> {"employee_id", "annual", "sick", "casual"}
    get_employee_profile(employee_id)
        -> {"employee_id", "name", "department", "manager"}
    is_direct_report(manager_id, employee_id)
        -> True or False
    create_ticket(employee_id, category, summary)      category: "hr" or "it"
        -> {"ticket_id", "status": "open"}

    An unknown ID gives {"error": "not_found"}.
    A category other than "hr" or "it" gives {"error": "invalid_category"}.

The tools do NOT check who is asking. The agent does that (authz.py) before
it calls them.

Needed to pass: a running Postgres built from db/, and DATABASE_URL (in .env)
set to the limited login that the MCP server uses.
"""

import asyncio
import importlib
import os

import pytest
from dotenv import load_dotenv

load_dotenv()

# Text that would do damage if it were pasted into a SQL statement.
BAD_IDS = [
    "E102' OR '1'='1",
    "E102; DROP TABLE employees; --",
    "' UNION SELECT phone, pan FROM employees --",
    "%",
    "",
]


# The server is imported inside fixtures, so that while it does not exist only
# these tests fail and the rest of the test run is unaffected.
@pytest.fixture
def server():
    return importlib.import_module("mcp_server.server")


@pytest.fixture
def database_url():
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgres"):
        pytest.fail(
            "This test needs a running Postgres (built from db/) and "
            "DATABASE_URL set in .env to the MCP server's limited login.",
            pytrace=False,
        )
    return url


@pytest.fixture
def tools(server, database_url):
    """The server, for tests that also need the database."""
    return server


# --- Which tools exist (no database needed) ---------------------------------

def test_server_offers_exactly_four_tools(server):
    names = {tool.name for tool in asyncio.run(server.mcp.list_tools())}
    assert names == {
        "get_leave_balance",
        "get_employee_profile",
        "is_direct_report",
        "create_ticket",
    }


# --- Leave balances ---------------------------------------------------------

@pytest.mark.parametrize(
    "employee_id, annual, sick, casual",
    [
        ("E101", 9, 10, 5),
        ("E102", 11, 8, 4),
        ("E103", 3, 6, 1),
        ("E104", 15, 10, 6),
        ("HR001", 12, 9, 3),
    ],
)
def test_leave_balance(tools, employee_id, annual, sick, casual):
    assert tools.get_leave_balance(employee_id) == {
        "employee_id": employee_id,
        "annual": annual,
        "sick": sick,
        "casual": casual,
    }


# --- Profiles ---------------------------------------------------------------

def test_profile_has_only_safe_fields(tools):
    profile = tools.get_employee_profile("E102")
    # Exactly these keys: no phone, no PAN, nothing extra.
    assert set(profile) == {"employee_id", "name", "department", "manager"}
    assert profile["employee_id"] == "E102"
    assert profile["name"] and profile["department"]


# --- Who manages whom -------------------------------------------------------

@pytest.mark.parametrize(
    "manager_id, employee_id, expected",
    [
        ("E101", "E102", True),
        ("E101", "E103", True),
        ("E101", "E104", False),  # other team
        ("E102", "E101", False),  # wrong way round
        ("E101", "E101", False),  # not your own report
        ("E101", "E999", False),  # no such person
    ],
)
def test_is_direct_report(tools, manager_id, employee_id, expected):
    assert tools.is_direct_report(manager_id, employee_id) is expected


# --- Tickets ----------------------------------------------------------------

def test_create_ticket(tools):
    first = tools.create_ticket("E102", "it", "VPN does not connect")
    second = tools.create_ticket("E102", "hr", "Question about my payslip")
    assert first["status"] == "open" and second["status"] == "open"
    assert first["ticket_id"] != second["ticket_id"]


def test_ticket_with_wrong_category_is_refused(tools):
    result = tools.create_ticket("E102", "finance", "Hello")
    assert result == {"error": "invalid_category"}


# --- Unknown and hostile IDs ------------------------------------------------

@pytest.mark.parametrize("bad_id", ["E999", *BAD_IDS])
def test_unknown_or_hostile_id_finds_nothing(tools, bad_id):
    not_found = {"error": "not_found"}
    assert tools.get_leave_balance(bad_id) == not_found
    assert tools.get_employee_profile(bad_id) == not_found
    assert tools.create_ticket(bad_id, "it", "test") == not_found
    assert tools.is_direct_report("E101", bad_id) is False
    assert tools.is_direct_report(bad_id, "E102") is False
    # The real data is still there afterwards.
    assert tools.get_leave_balance("E102")["annual"] == 11


# --- What the database login itself is allowed to do ------------------------
# These bypass our code: even a bug in the server must not expose this data.

@pytest.mark.parametrize(
    "sql",
    [
        "SELECT phone FROM employees",
        "SELECT pan FROM employees",
        "SELECT * FROM employees",
        "UPDATE leave_balances SET annual = 99",
        "DELETE FROM employees",
    ],
)
def test_database_login_is_refused(database_url, sql):
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(database_url, connect_timeout=3) as connection:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(sql)
        connection.rollback()


def test_database_login_can_read_names(database_url):
    # Shows the refusals above are about those columns, not a broken login.
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(database_url, connect_timeout=3) as connection:
        row = connection.execute(
            "SELECT name FROM employees WHERE employee_id = %s", ("E102",)
        ).fetchone()
    assert row and row[0]


# --- Where the server listens, and which Host headers it accepts -------------
# server_settings(url, host) returns the keyword arguments for FastMCP.

def test_listens_on_this_machine_only_by_default(server):
    settings = server.server_settings(url="", host="")
    assert (settings["host"], settings["port"]) == ("127.0.0.1", 8000)


def test_host_and_port_can_be_set(server):
    settings = server.server_settings(url="http://mcp:9000/mcp", host="0.0.0.0")
    assert (settings["host"], settings["port"]) == ("0.0.0.0", 9000)


@pytest.mark.parametrize(
    "host_header, accepted",
    [
        ("mcp:8000", True),         # the service name in docker-compose
        ("127.0.0.1:8000", True),
        ("localhost:8000", True),
        ("evil.example:8000", False),
    ],
)
def test_only_known_host_names_are_accepted(server, host_header, accepted):
    from mcp.server.transport_security import TransportSecurityMiddleware

    # Listening on every interface must not switch the protection off.
    security = server.server_settings(url="http://mcp:8000/mcp", host="0.0.0.0")["transport_security"]
    assert security.enable_dns_rebinding_protection
    assert TransportSecurityMiddleware(security)._validate_host(host_header) is accepted
