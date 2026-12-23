"""Turn a spoken employee ID into the written form: "E one oh two" -> "E102"."""

import re

DIGITS = {"zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4",
          "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}
PREFIX = re.compile(r"\b(H[\s.\-]*R|E)\b", re.IGNORECASE)
# One spoken or written piece of the number, with any pause punctuation before it.
PIECE = re.compile(r"[\s,.\-]*\b(?:(double)\s+)?(\d+|" + "|".join(DIGITS) + r")\b", re.IGNORECASE)


def normalize_ids(text):
    """Join a prefix (E or HR) followed by exactly three digits. Anything else is unchanged."""
    out, done = [], 0
    for prefix in PREFIX.finditer(text):
        if prefix.start() < done:
            continue
        number, end = "", prefix.end()
        while len(number) < 3 and (piece := PIECE.match(text, end)):
            digits = DIGITS.get(piece[2].lower(), piece[2])
            number += digits * 2 if piece[1] else digits
            end = piece.end()
        if len(number) == 3:
            letters = "HR" if len(prefix[1]) > 1 else "E"
            out += [text[done:prefix.start()], letters + number]
            done = end
    return "".join(out) + text[done:]
