"""Tests for app/guardrails/pii.py (not written yet).

Interface:
    redact(text: str) -> str
    Returns the text with personal data replaced by one of these:
    [EMAIL] [PHONE] [AADHAAR] [PAN] [CARD] [SSN] [BANK_ACCOUNT]

All numbers below are made up.
"""

import pytest

from app.guardrails.pii import redact


# Rule: personal data is replaced, and the rest of the sentence is untouched.
@pytest.mark.parametrize(
    "text, expected",
    [
        ("Mail me at priya.k@gmail.com today", "Mail me at [EMAIL] today"),
        # Being at example.com is not enough: only the helpdesk addresses are allowed.
        ("Mail me at priya.k@example.com today", "Mail me at [EMAIL] today"),
        ("My phone is 9876543210.", "My phone is [PHONE]."),
        ("Call +91 98765 43210 now", "Call [PHONE] now"),
        ("My Aadhaar is 2345 6789 0123.", "My Aadhaar is [AADHAAR]."),
        ("My PAN is ABCDE1234F.", "My PAN is [PAN]."),
        ("Card 4111 1111 1111 1111 was charged", "Card [CARD] was charged"),
        ("My SSN is 123-45-6789.", "My SSN is [SSN]."),
        ("My bank account number is 12345678901234.", "My bank account number is [BANK_ACCOUNT]."),
    ],
)
def test_redacts_personal_data(text, expected):
    assert redact(text) == expected


# Rule: ordinary helpdesk text must not be damaged.
@pytest.mark.parametrize(
    "text",
    [
        # The public helpdesk addresses written in data/policies/*.md.
        "Email hr@example.com.",
        "Email finance@example.com.",
        "Report it to it-help@example.com on the same day.",
        # Employee IDs and policy numbers.
        "How many leaves does E102 have?",
        "Submit claims within 30 days.",
        "Change your password every 180 days.",
    ],
)
def test_keeps_safe_text(text):
    assert redact(text) == text


# Rule: a number counts as a card only if it passes the Luhn checksum.
def test_number_failing_luhn_is_not_a_card():
    assert "[CARD]" not in redact("Order 4111 1111 1111 1112 has shipped")
