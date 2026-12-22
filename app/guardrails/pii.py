"""Replace personal data in a text with labels such as [PHONE]."""

import re

# Public helpdesk addresses from data/policies. These are not personal data.
PUBLIC_EMAILS = {"hr@example.com", "finance@example.com", "it-help@example.com"}

EMAIL = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"

# A long number counts as a bank account only if "account" or "a/c" comes just before.
# Group 1 is the label (kept), group 2 is the number (replaced).
BANK_ACCOUNT = r"(?i)\b((?:account|acct|a/c)\b\D{0,20})(\d{9,18})(?!\d)"

# 13 to 19 digits, possibly split by spaces or dashes.
CARD = r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)"

# Either "+<country code> number", or a 10-digit Indian mobile starting 6-9.
PHONE_WITH_PLUS = r"\+\d(?:[ -]?\d){7,13}(?!\d)"
PHONE_INDIAN = r"(?<!\w)0?[6-9]\d{4}[ -]?\d{5}(?!\w)"

# 12 digits in groups of 4, not starting with 0 or 1, not part of a longer number.
AADHAAR = r"(?<!\d)(?<!\d[ -])[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?![ -]?\d)"

# US social security number: 123-45-6789.
SSN = r"\b\d{3}-\d{2}-\d{4}\b"

# Indian tax ID: 5 letters, 4 digits, 1 letter.
PAN = r"(?i)\b[A-Z]{5}\d{4}[A-Z]\b"


def passes_luhn(number):
    """The checksum that real card numbers satisfy."""
    digits = [int(c) for c in number if c.isdigit()]
    total = 0
    # Walk from the right and double every second digit.
    for position, digit in enumerate(reversed(digits)):
        if position % 2 == 1:
            digit = digit * 2
            if digit > 9:
                digit = digit - 9
        total = total + digit
    return total % 10 == 0


def replace_email(match):
    """Keep public addresses, hide all others."""
    if match.group().lower() in PUBLIC_EMAILS:
        return match.group()
    return "[EMAIL]"


def replace_card(match):
    """Hide the number only if it passes the card checksum."""
    if passes_luhn(match.group()):
        return "[CARD]"
    return match.group()


def redact(text):
    """Return the text with personal data replaced by labels."""
    # Order matters: the more specific rules run first.
    text = re.sub(EMAIL, replace_email, text)
    text = re.sub(BANK_ACCOUNT, r"\1[BANK_ACCOUNT]", text)
    text = re.sub(CARD, replace_card, text)
    text = re.sub(PHONE_WITH_PLUS, "[PHONE]", text)
    text = re.sub(PHONE_INDIAN, "[PHONE]", text)
    text = re.sub(AADHAAR, "[AADHAAR]", text)
    text = re.sub(SSN, "[SSN]", text)
    text = re.sub(PAN, "[PAN]", text)
    return text
