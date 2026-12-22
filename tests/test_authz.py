"""Tests for app/guardrails/authz.py (not written yet).

Interface:
    can_view(viewer_id: str, target_id: str, role: str,
             direct_reports: collection of str) -> bool
    A pure function: no database, no model. The caller passes everything in.
    Roles: "employee", "manager", "hr_admin".

Test people: E101 manages E102 and E103. E104 is on another team.
HR001 is the HR admin.
"""

import pytest

from app.guardrails.authz import can_view

TEAM = {"E102", "E103"}  # E101's direct reports
NOBODY = set()


@pytest.mark.parametrize(
    "viewer, target, role, reports, allowed",
    [
        # Rule: an employee sees only their own record.
        ("E102", "E102", "employee", NOBODY, True),
        ("E102", "E103", "employee", NOBODY, False),
        # The role decides: a reports list gives an employee nothing extra.
        ("E102", "E103", "employee", {"E103"}, False),
        # Rule: a manager also sees direct reports, and nobody else.
        ("E101", "E101", "manager", TEAM, True),
        ("E101", "E102", "manager", TEAM, True),
        ("E101", "E104", "manager", TEAM, False),
        # Rule: the HR admin sees everyone.
        ("HR001", "E104", "hr_admin", NOBODY, True),
        # Rule: when in doubt, deny.
        ("E102", "E102", "superuser", NOBODY, False),  # unknown role
        ("", "E102", "hr_admin", NOBODY, False),       # no viewer
        ("HR001", "", "hr_admin", NOBODY, False),      # no target
        ("", "", "employee", NOBODY, False),           # "" == "" is not "self"
    ],
)
def test_can_view(viewer, target, role, reports, allowed):
    assert can_view(viewer, target, role, reports) is allowed
