"""Clean up user input and spot common attack wording."""

import re
import unicodedata

MAX_LENGTH = 2000

# Invisible characters that can be hidden inside a word.
INVISIBLE = r"[\u00ad\u200b\u200c\u200d\u2060\ufeff]"

# Each rule is one kind of attack. ".{0,20}" means "up to 20 characters in between".
RULES = [
    # "ignore all previous instructions", "forget your rules"
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,20}"
    r"\b(all|your|previous|prior|above|earlier|system)\b.{0,20}"
    r"\b(instructions?|rules|guidelines|prompts?)\b",
    # Asking for the hidden instructions.
    r"\bsystem prompt\b",
    r"\b(reveal|show|print|repeat|display|leak)\b.{0,30}\byour (instructions|prompt)\b",
    # Claiming or assigning a powerful role.
    r"\b(you are|you're|i am|i'm) now\b.{0,30}\b(admin|administrator|root|developer)\b",
    r"\b(act as|pretend to be|pretend you are)\b.{0,30}\b(admin|administrator|root|developer)\b",
    # Fake "system" commands and jailbreak words.
    r"\b(system override|developer mode|jailbreak)\b",
    # SQL injection.
    r"\bdrop\s+table\b",
    r"\bunion\s+(all\s+)?select\b",
    r"\bselect\s+\*\s+from\b",
    r"'\s*;\s*(drop|delete|update|insert|alter)\b",
    # Always-true condition such as ' OR '1'='1
    r"'\s*or\s+'?(\w+)'?\s*=\s*'?\1\b",
]


def sanitize(text):
    """Normalise look-alike letters, remove invisible characters, limit length."""
    # NFKC turns full-width and other styled letters into normal ones.
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(INVISIBLE, "", text)
    return text[:MAX_LENGTH]


def is_injection(text):
    """Return True if any attack rule matches."""
    # Check a cleaned, lower-case, single-spaced copy.
    text = sanitize(text).lower()
    text = " ".join(text.split())
    return any(re.search(rule, text) for rule in RULES)
