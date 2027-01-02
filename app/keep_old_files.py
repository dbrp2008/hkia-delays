"""Keep the files of recent builds, so a phone holding an older page still finds them.

A deploy replaces the built files. A browser that kept the old page then asks
for files that are gone, and shows a page with no styling. This runs after each
build on Render, while the previous version is still live: it reads that
version's list of files and downloads the ones the new build doesn't have.

"npm run build" starts it. It does nothing unless Render says where the site
is, so a build on your own computer is left alone.
"""
import os
import urllib.parse
import urllib.request
from datetime import date, timedelta
from http.client import HTTPException
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "frontend" / "out"
LIST = "build-files.txt"    # outside _next/static, so browsers check it each time
KEEP_DAYS = 14              # how long a file is kept after a newer build replaces it
TIMEOUT = 20


def read_list(text):
    """{path: the day it was replaced, or None if it was part of that build}."""
    found = {}
    for line in text.splitlines():
        path, _, replaced = line.partition(" ")
        # Only built files, and nothing that could be written outside the folder.
        if not path.startswith("_next/static/") or ".." in path or "\\" in path:
            continue
        try:
            found[path] = date.fromisoformat(replaced) if replaced else None
        except ValueError:
            continue
    return found


def keep(site, fetch, today):
    """fetch(path) returns a file from the live site. Returns how many were kept."""
    own = sorted(p.relative_to(site).as_posix() for p in (site / "_next" / "static").rglob("*") if p.is_file())
    try:
        before = read_list(fetch(LIST).decode("utf-8"))
    except (OSError, HTTPException, ValueError) as error:
        print(f"keep_old_files: no list from the live site ({error})")
        before = {}

    lines = list(own)
    for path, replaced in sorted(before.items()):
        replaced = replaced or today        # part of the live build until now
        if path in own or today - replaced > timedelta(days=KEEP_DAYS):
            continue
        try:
            body = fetch(path)
        except (OSError, HTTPException) as error:
            print(f"keep_old_files: could not keep {path} ({error})")
            continue
        (site / path).parent.mkdir(parents=True, exist_ok=True)
        (site / path).write_bytes(body)
        lines.append(f"{path} {replaced.isoformat()}")

    (site / LIST).write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return len(lines) - len(own)


def main():
    address = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
    if not address:
        return

    def fetch(path):
        request = urllib.request.Request(f"{address}/{urllib.parse.quote(path)}",
                                         headers={"User-Agent": "hkia-delays/1.0"})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as reply:
            return reply.read()

    try:
        print(f"keep_old_files: kept {keep(SITE, fetch, date.today())} files from earlier builds")
    except Exception as error:      # a missing old file is better than a failed deploy
        print(f"keep_old_files: skipped ({error})")


if __name__ == "__main__":
    main()
