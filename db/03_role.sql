-- The login the MCP server uses: it may read only the columns listed here,
-- and may add tickets. It cannot change or delete anything.

\getenv mcp_password MCP_DB_PASSWORD
CREATE ROLE mcp_app LOGIN PASSWORD :'mcp_password';

GRANT SELECT (employee_id, name, department, manager_id) ON employees TO mcp_app;
GRANT SELECT ON leave_balances TO mcp_app;
GRANT INSERT (employee_id, category, summary) ON tickets TO mcp_app;
GRANT SELECT (ticket_id, status) ON tickets TO mcp_app;
