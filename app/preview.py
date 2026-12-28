"""What a shared link looks like when it is pasted into WhatsApp and the like.

Those apps send a robot to read the page, and the robot doesn't run the page's
code. So for robots alone the server writes the flight's news into the page.
People get the plain page, which is no slower to load than before.
"""
import html
import re

from app.stats import FEW

NAME = "HKG Delay Board"
ABOUT = "How often flights to and from Hong Kong airport are late."
ROBOTS = re.compile("WhatsApp|facebookexternalhit|Twitterbot|LinkedInBot|Slackbot|"
                    "Discordbot|TelegramBot|SkypeUriPreview", re.IGNORECASE)


def duration(minutes):
    """"45 min", "15 h 38 min", the same as on the page."""
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} h {rest} min" if rest else f"{hours} h"


def describe(results, board, today, live=True):
    """(title, description) for one flight.

    results: what a search found. board: today's entries, by (direction, cargo).
    A title about today carries the date, because apps keep old previews.
    """
    main = max(results, key=lambda r: r["stats"]["counted"])
    flight, stats = main["flight_no"], main["stats"]
    todays = [(key, e) for key, entries in board.items() for e in entries
              if e["date"] == today.isoformat()]
    late = [(e["minutes"], key) for key, e in todays if (e["minutes"] or 0) >= 30]
    day = f"{today.day} {today:%b}"

    if late:
        minutes, key = max(late)
        title = f"{flight}: {duration(minutes)} late on {day}"
        main = next((r for r in results if (r["direction"], r["cargo"]) == key), main)
        stats = main["stats"]
    elif todays and all(e["state"] == "cancelled" for _, e in todays):
        title = f"{flight}: cancelled on {day}"
    elif stats["counted"] >= FEW:
        title = f"{flight}: 30+ min late {round(100 * stats['late30'] / stats['counted'])}% of the time"
    else:
        title = f"{flight} · {NAME}"

    way = "Leaving Hong Kong for" if main["direction"] == "departure" else "Arriving in Hong Kong from"
    record = (f"30+ minutes late on {stats['late30']} of its last {stats['counted']} flights. "
              if stats["counted"] >= FEW else "")
    invite = "Open for today's status." if live else ""
    return title, f"{way} {', '.join(main['stops'])}. {record}{invite}".strip()


def add_tags(page, title, description):
    """Put the title and the preview tags into the built page."""
    tags = "".join(
        f'<meta property="{name}" content="{html.escape(value)}"/>'
        for name, value in (("og:title", title), ("og:description", description),
                            ("og:site_name", NAME), ("og:type", "website")))
    page = page.replace(f"<title>{NAME}</title>", f"<title>{html.escape(title)}</title>")
    return page.replace("</head>", tags + "</head>", 1)
