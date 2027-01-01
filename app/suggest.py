"""What did someone mean when their flight number isn't on record?"""
from datetime import date
from difflib import get_close_matches

from app.flight_number import PATTERN

MOST = 3        # never offer more than this


def split(number):
    """"UA821" becomes ("UA", "821"). None if it isn't a flight number."""
    match = PATTERN.fullmatch(number)
    return match.groups() if match else None


def one_off(a, b):
    """True if the two differ in exactly one place."""
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1


def for_typing(rows):
    """Put known numbers in the order to offer them while someone is typing.

    rows: dicts with number, records and own. An airline's own flights come
    first, then the numbers with the most flights. The browser keeps this order.
    """
    def order(row):
        code, digits = split(row["number"])
        return (not row["own"], -row["records"], code, int(digits))
    return sorted((row for row in rows if split(row["number"])), key=order)


def suggestions(typed, records, last_flown=None):
    """Pick likely flight numbers, best first.

    typed: a normalised number that was not found, such as "YA821"
    records: {known number: how many flights it has}
    last_flown: {known number: date of its latest flight}

    Two kinds of typo are caught:
    1. the right airline with one wrong digit, the most recently flown first;
       failing that, the nearest number (a digit missing, extra or swapped)
    2. exactly the right number with one wrong letter in the airline code
    """
    code, digits = split(typed)
    same_airline = [n for n in records if (split(n) or ("",))[0] == code]
    picked = [n for n in same_airline if one_off(n, typed)]
    last_flown = last_flown or {}
    picked.sort(key=lambda n: (last_flown.get(n, date.min), records[n], n), reverse=True)
    picked = picked or get_close_matches(typed, same_airline, n=1, cutoff=0.75)

    one_letter_off = []
    for number in records:
        parts = split(number)
        if parts and parts[1] == digits and one_off(parts[0], code):
            one_letter_off.append(number)
    one_letter_off.sort(key=lambda n: (-records[n], n))     # busiest first

    return (picked + one_letter_off)[:MOST]
