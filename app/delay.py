"""Work out how late a flight was from the airport's status text."""
import logging
import re
from datetime import datetime

# A finished flight: "Dep 00:18" or "At gate 23:51", sometimes followed by
# the date it happened, as in "Dep 02:00 (26/12/2026)".
FINISHED = re.compile(r"(?:Dep|At gate) (\d\d:\d\d)(?: \((\d\d/\d\d/\d{4})\))?")

# Statuses we know about that have no actual time, so there is no delay yet.
NO_TIME = {"", "Cancelled", "Delayed", "Boarding Soon", "Boarding",
           "Final Call", "Gate Closed"}


def delay_minutes(block_date, time, status):
    """Return minutes late (negative means early), or None if not known.

    block_date: the date of the day block, "YYYY-MM-DD"
    time: the scheduled time, "HH:MM"
    status: the airport's status text
    """
    status = status or ""
    match = FINISHED.fullmatch(status)
    if not match:
        # "Landed" (seen on live arrivals) is not at the gate yet.
        if status not in NO_TIME and not status.startswith(("Est at ", "Landed ")):
            logging.warning("unrecognised flight status: %r", status)
        return None

    actual_time, actual_date = match.groups()
    scheduled = datetime.strptime(f"{block_date} {time}", "%Y-%m-%d %H:%M")
    # No date in the status means it happened on the block's own date.
    if actual_date:
        day = datetime.strptime(actual_date, "%d/%m/%Y").date()
    else:
        day = scheduled.date()
    actual = datetime.combine(day, datetime.strptime(actual_time, "%H:%M").time())

    # Both times are Hong Kong time, so they can be subtracted directly.
    return int((actual - scheduled).total_seconds() // 60)
