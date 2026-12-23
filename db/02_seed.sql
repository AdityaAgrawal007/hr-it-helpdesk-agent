-- All people and numbers here are made up. Phone and PAN are obviously fake.

INSERT INTO employees (employee_id, name, department, manager_id, phone, pan) VALUES
    ('HR001', 'Priya Nair',   'Human Resources', NULL,   '0000000001', 'AAAAA0000A'),
    ('E101',  'Asha Verma',   'Engineering',     NULL,   '0000000101', 'AAAAA0101A'),
    ('E102',  'Rohan Mehta',  'Engineering',     'E101', '0000000102', 'AAAAA0102A'),
    ('E103',  'Neha Iyer',    'Engineering',     'E101', '0000000103', 'AAAAA0103A'),
    ('E104',  'Kabir Sethi',  'Sales',           NULL,   '0000000104', 'AAAAA0104A');

INSERT INTO leave_balances (employee_id, annual, sick, casual) VALUES
    ('HR001', 12,  9, 3),
    ('E101',   9, 10, 5),
    ('E102',  11,  8, 4),
    ('E103',   3,  6, 1),
    ('E104',  15, 10, 6);
