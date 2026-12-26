"""Make flight numbers comparable, so "GK28", "gk028" and "GK 028" all match."""
import re

# Airline code (2 characters with at least one letter, or 3 letters), leading
# zeros, then the number, which may end in a letter (as in "CX 162D").
PATTERN = re.compile(r"([A-Z][A-Z0-9]|[0-9][A-Z]|[A-Z]{3})0*(\d+[A-Z]?)")


def normalise(text):
    """Return the flight number as "GK28", or None if it isn't one."""
    match = PATTERN.fullmatch("".join(text.split()).upper())
    if not match:
        return None
    airline, number = match.groups()
    return airline + number
