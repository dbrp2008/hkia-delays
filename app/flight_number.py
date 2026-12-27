"""Make flight numbers comparable, so "GK28", "gk028" and "GK 028" all match.

A number can end in a letter. The airport lists a UA 878 that has slipped badly
as "UA 878D". It is still UA 878 to a passenger, so the letter is dropped from
anything that is searched or counted. The database keeps the number as listed.
"""
import re

# Airline code (2 characters with at least one letter, or 3 letters), leading
# zeros, then the number, then perhaps a letter, which is not kept.
PATTERN = re.compile(r"([A-Z][A-Z0-9]|[0-9][A-Z]|[A-Z]{3})0*(\d+)[A-Z]?")
SUFFIX = re.compile(r"(?<=\d)[A-Z]$")
# Dropped before matching: spaces, dots, hyphens and quotes, including the long
# dashes and curly quotes that phones put in. Anything else, such as "/" or "&",
# stays, so that two numbers are never glued into one.
IGNORED = re.compile("[\\s.'\"\\-\u2010-\u2015\u2018\u2019\u201c\u201d]")


def plain(flight_no):
    """A listed number without its letter: "UA 878D" becomes "UA 878"."""
    return SUFFIX.sub("", flight_no)


def variants(number):
    """A normalised number, and the ways older records may have saved it."""
    return [number] + [number + letter for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]


def normalise(text):
    """Return the flight number as "GK28", or None if it isn't one."""
    match = PATTERN.fullmatch(IGNORED.sub("", text).upper())
    if not match:
        return None
    airline, number = match.groups()
    return airline + number
