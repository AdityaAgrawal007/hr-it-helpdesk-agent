-- Runs once, when the database volume is first created.

CREATE TABLE employees (
    employee_id TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    department  TEXT NOT NULL,
    manager_id  TEXT REFERENCES employees,
    phone       TEXT NOT NULL,   -- private: the MCP login cannot read it
    pan         TEXT NOT NULL    -- private: the MCP login cannot read it
);

-- Days of leave remaining.
CREATE TABLE leave_balances (
    employee_id TEXT PRIMARY KEY REFERENCES employees,
    annual      INTEGER NOT NULL,
    sick        INTEGER NOT NULL,
    casual      INTEGER NOT NULL
);

CREATE TABLE tickets (
    ticket_id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id TEXT NOT NULL REFERENCES employees,
    category    TEXT NOT NULL CHECK (category IN ('hr', 'it')),
    summary     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'open',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
