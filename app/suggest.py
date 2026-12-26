"""What did someone mean when their flight number isn't on record?"""
from difflib import get_close_matches

from app.flight_number import PATTERN

MOST = 3        # never offer more than this


def split(number):
    """"UA821" becomes ("UA", "821"). None if it isn't a flight number."""
    match = PATTERN.fullmatch(number)
    return match.groups() if match else None


def suggestions(typed, records):
    """Pick likely flight numbers, best first.

    typed: a normalised number that was not found, such as "YA821"
    records: {known number: how many flights it has}

    Two kinds of typo are caught:
    1. the right airline with a slightly wrong number
    2. exactly the right number with one wrong letter in the airline code
    """
    code, digits = split(typed)
    same_airline = [n for n in records if (split(n) or ("",))[0] == code]
    picked = get_close_matches(typed, same_airline, n=1, cutoff=0.75)

    one_letter_off = []
    for number in records:
        parts = split(number)
        if (parts and parts[1] == digits and len(parts[0]) == len(code)
                and sum(a != b for a, b in zip(parts[0], code)) == 1):
            one_letter_off.append(number)
    one_letter_off.sort(key=lambda n: (-records[n], n))     # busiest first

    return (picked + one_letter_off)[:MOST]
